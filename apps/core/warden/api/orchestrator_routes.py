"""Orchestrator API — task runs, schedules, queues, and event triggers."""

from __future__ import annotations

import asyncio
import json
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from warden.api.deps import (
    get_approval_service,
    get_orchestrator_service,
    get_policy_engine,
    get_redis,
)
from warden.api.orchestrator_schemas import (
    BatchTriggerRequest,
    BatchTriggerResponse,
    EventIngressRequest,
    EventIngressResponse,
    EventTriggerCreateRequest,
    EventTriggerSummary,
    QueuePauseRequest,
    QueueStatus,
    RunDetail,
    RunMetadataPatchRequest,
    RunSummary,
    RunTagsRequest,
    ScheduleCreateRequest,
    ScheduleSummary,
    ScheduleUpdateRequest,
    StepRunSummary,
    TaskRegisterRequest,
    TaskSummary,
    TriggerRunRequest,
    WaitCompleteRequest,
    WaitCreateRequest,
    WaitTokenSummary,
)
from warden.approvals.service import ApprovalService
from warden.db.models import TaskDefinition, TaskRun
from warden.orchestrator.queue import RUN_EVENTS_CHANNEL, RunQueue
from warden.orchestrator.service import OrchestratorService
from warden.policy.engine import PolicyEngine

router = APIRouter(prefix="/v1", tags=["orchestrator"])


def _task_summary(task: TaskDefinition) -> TaskSummary:
    return TaskSummary(
        id=task.id,
        name=task.name,
        description=task.description or "",
        steps=task.steps or [],
        retry_config=task.retry_config or {},
        queue_config=task.queue_config or {},
        handler_type=task.handler_type,
        webhook_url=task.webhook_url,
        active=task.active,
        machine=task.machine,
        max_duration_seconds=task.max_duration_seconds,
        ttl_seconds=task.ttl_seconds,
        created_at=task.created_at,
    )


def _run_summary(run: TaskRun) -> RunSummary:
    return RunSummary(
        id=run.id,
        task_id=run.task_id,
        status=run.status,
        payload=run.payload or {},
        output=run.output,
        error=run.error,
        attempt=run.attempt,
        max_attempts=run.max_attempts,
        idempotency_key=run.idempotency_key,
        delay_until=run.delay_until,
        tags=run.tags or [],
        metadata=run.run_metadata or {},
        trace_id=run.trace_id,
        agent_id=run.agent_id,
        priority=run.priority,
        queue_name=run.queue_name,
        scheduled_at=run.scheduled_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        created_at=run.created_at,
    )


def _step_summary(step) -> StepRunSummary:
    return StepRunSummary(
        id=step.id,
        run_id=step.run_id,
        step_index=step.step_index,
        step_name=step.step_name,
        action_id=step.action_id,
        approval_id=step.approval_id,
        status=step.status,
        input=step.input_data or {},
        output=step.output_data,
        error=step.error,
    )


@router.post("/tasks", response_model=TaskSummary)
async def register_task(
    body: TaskRegisterRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> TaskSummary:
    task = await orchestrator.register_task(
        task_id=body.id,
        name=body.name,
        description=body.description,
        steps=body.steps,
        retry_config=body.retry_config,
        queue_config=body.queue_config,
        handler_type=body.handler_type,
        webhook_url=body.webhook_url,
        active=body.active,
        machine=body.machine,
        max_duration_seconds=body.max_duration_seconds,
        ttl_seconds=body.ttl_seconds,
    )
    return _task_summary(task)


@router.get("/tasks", response_model=list[TaskSummary])
async def list_tasks(
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> list[TaskSummary]:
    tasks = await orchestrator.list_tasks()
    return [_task_summary(t) for t in tasks]


@router.get("/tasks/{task_id}", response_model=TaskSummary)
async def get_task(
    task_id: str,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> TaskSummary:
    task = await orchestrator.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _task_summary(task)


@router.post("/tasks/{task_id}/trigger", response_model=RunSummary)
async def trigger_task(
    task_id: str,
    body: TriggerRunRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunSummary:
    try:
        run = await orchestrator.trigger_run(
            task_id=task_id,
            payload=body.payload,
            agent_id=body.agent_id,
            idempotency_key=body.idempotency_key,
            delay_seconds=body.delay_seconds,
            tags=body.tags,
            metadata=body.metadata,
            priority=body.priority,
            parent_run_id=body.parent_run_id,
            root_run_id=body.root_run_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _run_summary(run)


@router.post("/tasks/{task_id}/batch-trigger", response_model=BatchTriggerResponse)
async def batch_trigger_task(
    task_id: str,
    body: BatchTriggerRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> BatchTriggerResponse:
    try:
        runs = await orchestrator.batch_trigger(
            task_id=task_id,
            items=[item.model_dump() for item in body.items],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return BatchTriggerResponse(runs=[_run_summary(r) for r in runs])


@router.get("/runs", response_model=list[RunSummary])
async def list_runs(
    task_id: str | None = None,
    status: str | None = None,
    tag: str | None = None,
    limit: int = 50,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> list[RunSummary]:
    runs = await orchestrator.list_runs(
        task_id=task_id, status=status, tag=tag, limit=limit
    )
    return [_run_summary(r) for r in runs]


@router.patch("/runs/{run_id}/metadata", response_model=RunSummary)
async def patch_run_metadata(
    run_id: UUID,
    body: RunMetadataPatchRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunSummary:
    try:
        run = await orchestrator.update_run_metadata(
            run_id, body.metadata, merge=body.merge
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _run_summary(run)


@router.post("/runs/{run_id}/tags", response_model=RunSummary)
async def add_run_tags(
    run_id: UUID,
    body: RunTagsRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunSummary:
    try:
        run = await orchestrator.add_run_tags(run_id, body.tags)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _run_summary(run)


@router.post("/runs/{run_id}/waits", response_model=WaitTokenSummary)
async def create_waitpoint(
    run_id: UUID,
    body: WaitCreateRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> WaitTokenSummary:
    run = await orchestrator.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    token = await orchestrator.create_wait_token(
        run_id=run_id,
        step_id=body.step_id,
        timeout_seconds=body.timeout_seconds,
        data=body.data,
    )
    return WaitTokenSummary(
        id=token.id,
        run_id=token.run_id,
        step_id=token.step_id,
        status=token.status,
        timeout_at=token.timeout_at,
        data=token.data or {},
        completed_at=token.completed_at,
    )


@router.post("/triggers/events", response_model=EventIngressResponse)
async def ingest_event(
    body: EventIngressRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> EventIngressResponse:
    try:
        runs = await orchestrator.handle_event(
            event_name=body.event_name,
            payload=body.payload,
            agent_id=body.agent_id,
            tags=body.tags,
            metadata=body.metadata,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return EventIngressResponse(runs=[_run_summary(r) for r in runs])


@router.post("/triggers", response_model=EventTriggerSummary)
async def register_event_trigger(
    body: EventTriggerCreateRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> EventTriggerSummary:
    try:
        trigger = await orchestrator.register_event_trigger(
            event_name=body.event_name,
            task_id=body.task_id,
            filter=body.filter,
            payload_template=body.payload_template,
            active=body.active,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return EventTriggerSummary(
        id=trigger.id,
        event_name=trigger.event_name,
        task_id=trigger.task_id,
        filter=trigger.filter or {},
        payload_template=trigger.payload_template or {},
        active=trigger.active,
        created_at=trigger.created_at,
    )


@router.get("/triggers", response_model=list[EventTriggerSummary])
async def list_event_triggers(
    event_name: str | None = None,
    task_id: str | None = None,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> list[EventTriggerSummary]:
    triggers = await orchestrator.list_event_triggers(
        event_name=event_name, task_id=task_id
    )
    return [
        EventTriggerSummary(
            id=t.id,
            event_name=t.event_name,
            task_id=t.task_id,
            filter=t.filter or {},
            payload_template=t.payload_template or {},
            active=t.active,
            created_at=t.created_at,
        )
        for t in triggers
    ]


@router.delete("/triggers/{trigger_id}")
async def delete_event_trigger(
    trigger_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> dict:
    try:
        await orchestrator.delete_event_trigger(trigger_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted", "trigger_id": str(trigger_id)}


@router.get("/runs/{run_id}", response_model=RunDetail)
async def get_run(
    run_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunDetail:
    detail = await orchestrator.get_run_with_steps(run_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Run not found")
    run, steps = detail
    return RunDetail(**_run_summary(run).model_dump(), steps=[_step_summary(s) for s in steps])


@router.post("/runs/{run_id}/cancel", response_model=RunSummary)
async def cancel_run(
    run_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunSummary:
    try:
        run = await orchestrator.cancel_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _run_summary(run)


@router.post("/runs/{run_id}/replay", response_model=RunSummary)
async def replay_run(
    run_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> RunSummary:
    try:
        run = await orchestrator.replay_run(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _run_summary(run)


@router.post("/runs/{run_id}/advance", response_model=RunDetail)
async def advance_run(
    run_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
    policy_engine: PolicyEngine = Depends(get_policy_engine),
    approvals: ApprovalService = Depends(get_approval_service),
) -> RunDetail:
    try:
        await orchestrator.advance_run(
            run_id,
            policy_engine=policy_engine,
            approvals=approvals,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    detail = await orchestrator.get_run_with_steps(run_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Run not found")
    run, steps = detail
    return RunDetail(**_run_summary(run).model_dump(), steps=[_step_summary(s) for s in steps])


@router.get("/runs/stream/events")
async def runs_event_stream(
    request: Request,
    redis: aioredis.Redis = Depends(get_redis),
):
    """Server-Sent Events stream for orchestrator run lifecycle."""

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(RUN_EVENTS_CHANNEL)
        try:
            yield 'event: ping\ndata: {"ok":true}\n\n'
            last_keepalive = asyncio.get_event_loop().time()
            while True:
                if await request.is_disconnected():
                    break
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if message:
                    data = message["data"]
                    if isinstance(data, bytes):
                        data = data.decode("utf-8")
                    payload = json.loads(data)
                    event_type = payload.get("type", "message")
                    yield f"event: {event_type}\ndata: {json.dumps(payload)}\n\n"
                now = asyncio.get_event_loop().time()
                if now - last_keepalive > 15:
                    yield 'event: ping\ndata: {"ok":true}\n\n'
                    last_keepalive = now
        finally:
            await pubsub.unsubscribe(RUN_EVENTS_CHANNEL)
            await pubsub.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/schedules", response_model=ScheduleSummary)
async def create_schedule(
    body: ScheduleCreateRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> ScheduleSummary:
    try:
        sched = await orchestrator.create_schedule(
            task_id=body.task_id,
            cron=body.cron,
            timezone=body.timezone,
            payload=body.payload,
            active=body.active,
            deduplication_key=body.deduplication_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ScheduleSummary(
        id=sched.id,
        task_id=sched.task_id,
        cron=sched.cron,
        timezone=sched.timezone,
        payload=sched.payload_template or {},
        active=sched.active,
        deduplication_key=sched.deduplication_key,
        next_run_at=sched.next_run_at,
        last_run_at=sched.last_run_at,
        created_at=sched.created_at,
    )


@router.get("/schedules", response_model=list[ScheduleSummary])
async def list_schedules(
    task_id: str | None = None,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> list[ScheduleSummary]:
    schedules = await orchestrator.list_schedules(task_id=task_id)
    return [
        ScheduleSummary(
            id=s.id,
            task_id=s.task_id,
            cron=s.cron,
            timezone=s.timezone,
            payload=s.payload_template or {},
            active=s.active,
            deduplication_key=s.deduplication_key,
            next_run_at=s.next_run_at,
            last_run_at=s.last_run_at,
            created_at=s.created_at,
        )
        for s in schedules
    ]


@router.get("/schedules/{schedule_id}", response_model=ScheduleSummary)
async def get_schedule(
    schedule_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> ScheduleSummary:
    sched = await orchestrator.get_schedule(schedule_id)
    if not sched:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return ScheduleSummary(
        id=sched.id,
        task_id=sched.task_id,
        cron=sched.cron,
        timezone=sched.timezone,
        payload=sched.payload_template or {},
        active=sched.active,
        deduplication_key=sched.deduplication_key,
        next_run_at=sched.next_run_at,
        last_run_at=sched.last_run_at,
        created_at=sched.created_at,
    )


@router.patch("/schedules/{schedule_id}", response_model=ScheduleSummary)
async def update_schedule(
    schedule_id: UUID,
    body: ScheduleUpdateRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> ScheduleSummary:
    try:
        sched = await orchestrator.update_schedule(
            schedule_id,
            cron=body.cron,
            timezone=body.timezone,
            payload=body.payload,
            active=body.active,
            deduplication_key=body.deduplication_key,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ScheduleSummary(
        id=sched.id,
        task_id=sched.task_id,
        cron=sched.cron,
        timezone=sched.timezone,
        payload=sched.payload_template or {},
        active=sched.active,
        deduplication_key=sched.deduplication_key,
        next_run_at=sched.next_run_at,
        last_run_at=sched.last_run_at,
        created_at=sched.created_at,
    )


@router.delete("/schedules/{schedule_id}")
async def delete_schedule(
    schedule_id: UUID,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> dict:
    try:
        await orchestrator.delete_schedule(schedule_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "deleted", "schedule_id": str(schedule_id)}


@router.post("/waitpoints/{token_id}/complete", response_model=WaitTokenSummary)
async def complete_waitpoint(
    token_id: UUID,
    body: WaitCompleteRequest,
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
) -> WaitTokenSummary:
    try:
        token = await orchestrator.complete_wait_token(token_id, data=body.data)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return WaitTokenSummary(
        id=token.id,
        run_id=token.run_id,
        step_id=token.step_id,
        status=token.status,
        timeout_at=token.timeout_at,
        data=token.data or {},
        completed_at=token.completed_at,
    )


@router.get("/queues", response_model=list[QueueStatus])
async def list_queues(
    orchestrator: OrchestratorService = Depends(get_orchestrator_service),
    redis: aioredis.Redis = Depends(get_redis),
) -> list[QueueStatus]:
    queue = RunQueue(redis)
    tasks = await orchestrator.list_tasks()
    seen: set[str] = set()
    statuses: list[QueueStatus] = []
    depth = await queue.get_queue_depth()

    for task in tasks:
        name = (task.queue_config or {}).get("name", "default")
        if name in seen:
            continue
        seen.add(name)
        statuses.append(
            QueueStatus(
                name=name,
                depth=depth if name == "default" else 0,
                paused=await queue.is_queue_paused(name),
                concurrency_limit=int((task.queue_config or {}).get("concurrency_limit", 10)),
            )
        )

    if "default" not in seen:
        statuses.append(
            QueueStatus(
                name="default",
                depth=depth,
                paused=await queue.is_queue_paused("default"),
                concurrency_limit=10,
            )
        )
    return statuses


@router.post("/queues/{queue_name}/pause")
async def pause_queue(
    queue_name: str,
    body: QueuePauseRequest,
    redis: aioredis.Redis = Depends(get_redis),
) -> dict:
    queue = RunQueue(redis)
    await queue.set_queue_paused(queue_name, body.paused)
    return {"queue": queue_name, "paused": body.paused}


@router.post("/queues/{queue_name}/resume")
async def resume_queue(
    queue_name: str,
    redis: aioredis.Redis = Depends(get_redis),
) -> dict:
    queue = RunQueue(redis)
    await queue.set_queue_paused(queue_name, False)
    return {"queue": queue_name, "paused": False}

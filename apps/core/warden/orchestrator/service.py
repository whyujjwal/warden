"""Orchestrator service — task definitions, runs, schedules, waits, replay."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from croniter import croniter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.approvals.service import ApprovalService
from warden.db.models import Action, EventTrigger, Schedule, StepRun, TaskDefinition, TaskRun, WaitToken
from warden.ledger.service import AuditLedger
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.status import RunStatus, StepStatus
from warden.policy.engine import Decision, PolicyEngine


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OrchestratorService:
    def __init__(self, db: AsyncSession, queue: RunQueue | None = None):
        self.db = db
        self.queue = queue

    async def register_task(
        self,
        *,
        task_id: str,
        name: str,
        description: str = "",
        steps: list[dict] | None = None,
        retry_config: dict | None = None,
        queue_config: dict | None = None,
        handler_type: str = "inline",
        webhook_url: str | None = None,
        active: bool = True,
        machine: str = "default",
        max_duration_seconds: int | None = None,
        ttl_seconds: int | None = None,
    ) -> TaskDefinition:
        existing = await self.db.get(TaskDefinition, task_id)
        if existing:
            existing.name = name
            existing.description = description
            existing.steps = steps or []
            existing.retry_config = retry_config or {"max_attempts": 3}
            existing.queue_config = queue_config or {"name": "default", "concurrency_limit": 10}
            existing.handler_type = handler_type
            existing.webhook_url = webhook_url
            existing.active = active
            existing.machine = machine
            existing.max_duration_seconds = max_duration_seconds
            existing.ttl_seconds = ttl_seconds
            await self.db.commit()
            await self.db.refresh(existing)
            return existing

        task = TaskDefinition(
            id=task_id,
            name=name,
            description=description,
            steps=steps or [],
            retry_config=retry_config or {"max_attempts": 3},
            queue_config=queue_config or {"name": "default", "concurrency_limit": 10},
            handler_type=handler_type,
            webhook_url=webhook_url,
            active=active,
            machine=machine,
            max_duration_seconds=max_duration_seconds,
            ttl_seconds=ttl_seconds,
        )
        self.db.add(task)
        await self.db.commit()
        await self.db.refresh(task)
        return task

    async def get_task(self, task_id: str) -> TaskDefinition | None:
        return await self.db.get(TaskDefinition, task_id)

    async def list_tasks(self) -> list[TaskDefinition]:
        result = await self.db.execute(select(TaskDefinition).order_by(TaskDefinition.id))
        return list(result.scalars().all())

    async def trigger(
        self,
        *,
        task_id: str,
        payload: dict | None = None,
        agent_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
        delay_seconds: int | None = None,
        tags: list[str] | None = None,
        metadata: dict | None = None,
        priority: int = 0,
        parent_run_id: uuid.UUID | None = None,
        root_run_id: uuid.UUID | None = None,
    ) -> TaskRun:
        task = await self.get_task(task_id)
        if not task:
            raise ValueError(f"Task not found: {task_id}")

        if idempotency_key:
            existing = await self.db.execute(
                select(TaskRun).where(
                    TaskRun.task_id == task_id,
                    TaskRun.idempotency_key == idempotency_key,
                )
            )
            found = existing.scalar_one_or_none()
            if found:
                return found

        now = _utcnow()
        delay_until = None
        status = RunStatus.QUEUED.value
        if delay_seconds and delay_seconds > 0:
            delay_until = now + timedelta(seconds=delay_seconds)
            status = RunStatus.DELAYED.value

        queue_name = (task.queue_config or {}).get("name", "default")

        run_meta = dict(metadata or {})
        if parent_run_id:
            run_meta.setdefault("parent_run_id", str(parent_run_id))
        if root_run_id:
            run_meta.setdefault("root_run_id", str(root_run_id))
        elif parent_run_id:
            parent = await self.get_run(parent_run_id)
            if parent:
                run_meta.setdefault(
                    "root_run_id",
                    (parent.run_metadata or {}).get("root_run_id") or str(parent_run_id),
                )

        run = TaskRun(
            task_id=task_id,
            status=status,
            payload=payload or {},
            agent_id=agent_id,
            idempotency_key=idempotency_key,
            delay_until=delay_until,
            tags=tags or [],
            run_metadata=run_meta,
            trace_id=str(uuid.uuid4()),
            priority=priority,
            queue_name=queue_name,
            scheduled_at=now,
            attempt=1,
            max_attempts=int((task.retry_config or {}).get("max_attempts", 3)),
        )
        self.db.add(run)
        await self.db.flush()

        for i, step in enumerate(task.steps or []):
            self.db.add(
                StepRun(
                    run_id=run.id,
                    step_index=i,
                    step_name=step.get("name", f"step-{i}"),
                    status=StepStatus.PENDING.value,
                    input_data=step,
                )
            )

        await self.db.commit()
        await self.db.refresh(run)

        if status == RunStatus.QUEUED.value and self.queue:
            await self.queue.enqueue(run_id=run.id, task_id=task_id, priority=priority)
            await self.queue.publish_event(
                "run.created",
                {"run_id": str(run.id), "task_id": task_id, "status": status},
            )

        return run

    async def trigger_run(
        self,
        *,
        task_id: str,
        payload: dict | None = None,
        agent_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
        delay_seconds: int | None = None,
        tags: list[str] | None = None,
        metadata: dict | None = None,
        priority: int = 0,
        parent_run_id: uuid.UUID | None = None,
        root_run_id: uuid.UUID | None = None,
    ) -> TaskRun:
        return await self.trigger(
            task_id=task_id,
            payload=payload,
            agent_id=agent_id,
            idempotency_key=idempotency_key,
            delay_seconds=delay_seconds,
            tags=tags,
            metadata=metadata,
            priority=priority,
            parent_run_id=parent_run_id,
            root_run_id=root_run_id,
        )

    async def batch_trigger(
        self,
        *,
        task_id: str,
        items: list[dict],
    ) -> list[TaskRun]:
        runs = []
        for item in items:
            runs.append(
                await self.trigger(
                    task_id=task_id,
                    payload=item.get("payload"),
                    agent_id=item.get("agent_id"),
                    idempotency_key=item.get("idempotency_key"),
                    delay_seconds=item.get("delay_seconds"),
                    tags=item.get("tags"),
                    metadata=item.get("metadata"),
                    priority=item.get("priority", 0),
                    parent_run_id=item.get("parent_run_id"),
                    root_run_id=item.get("root_run_id"),
                )
            )
        return runs

    async def get_run(self, run_id: uuid.UUID) -> TaskRun | None:
        return await self.db.get(TaskRun, run_id)

    async def get_run_with_steps(
        self, run_id: uuid.UUID
    ) -> tuple[TaskRun, list[StepRun]] | None:
        run = await self.get_run(run_id)
        if not run:
            return None
        result = await self.db.execute(
            select(StepRun).where(StepRun.run_id == run_id).order_by(StepRun.step_index)
        )
        return run, list(result.scalars().all())

    async def list_runs(
        self,
        *,
        task_id: str | None = None,
        status: str | None = None,
        tag: str | None = None,
        limit: int = 50,
    ) -> list[TaskRun]:
        q = select(TaskRun).order_by(TaskRun.created_at.desc()).limit(limit)
        if task_id:
            q = q.where(TaskRun.task_id == task_id)
        if status:
            q = q.where(TaskRun.status == status)
        if tag:
            q = q.where(TaskRun.tags.contains([tag]))
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def cancel_run(self, run_id: uuid.UUID) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        if RunStatus(run.status).is_terminal:
            return run
        run.status = RunStatus.CANCELED.value
        run.finished_at = _utcnow()
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event("run.canceled", {"run_id": str(run_id)})
        return run

    async def replay_run(self, run_id: uuid.UUID) -> TaskRun:
        original = await self.get_run(run_id)
        if not original:
            raise ValueError("Run not found")
        return await self.trigger(
            task_id=original.task_id,
            payload=original.payload,
            agent_id=original.agent_id,
            tags=original.tags,
            metadata={**(original.run_metadata or {}), "replayed_from": str(run_id)},
        )

    async def update_run_metadata(
        self, run_id: uuid.UUID, metadata: dict, merge: bool = True
    ) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        if merge:
            run.run_metadata = {**(run.run_metadata or {}), **metadata}
        else:
            run.run_metadata = metadata
        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def add_run_tags(self, run_id: uuid.UUID, tags: list[str]) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        existing = set(run.tags or [])
        existing.update(tags)
        run.tags = sorted(existing)
        await self.db.commit()
        await self.db.refresh(run)
        return run

    async def mark_executing(self, run_id: uuid.UUID) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        run.status = RunStatus.EXECUTING.value
        run.started_at = run.started_at or _utcnow()
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event(
                "run.executing", {"run_id": str(run_id), "task_id": run.task_id}
            )
        return run

    async def mark_completed(self, run_id: uuid.UUID, output: Any = None) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        run.status = RunStatus.COMPLETED.value
        run.output = output
        run.finished_at = _utcnow()
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event("run.completed", {"run_id": str(run_id)})
        return run

    async def mark_failed(
        self, run_id: uuid.UUID, error: str, *, retry: bool = True
    ) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        run.error = error
        run.finished_at = _utcnow()

        if retry and run.attempt < run.max_attempts:
            run.attempt += 1
            run.status = RunStatus.QUEUED.value
            run.error = None
            run.finished_at = None
            await self.db.commit()
            if self.queue:
                await self.queue.enqueue(run_id=run.id, task_id=run.task_id, priority=run.priority)
                await self.queue.publish_event(
                    "run.retry", {"run_id": str(run_id), "attempt": run.attempt}
                )
            return run

        run.status = RunStatus.FAILED.value
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event(
                "run.failed", {"run_id": str(run_id), "error": error}
            )
        return run

    async def mark_waiting_approval(
        self, run_id: uuid.UUID, step_id: uuid.UUID, approval_id: uuid.UUID
    ) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        run.status = RunStatus.WAITING_APPROVAL.value
        run.checkpoint = {
            "step_id": str(step_id),
            "approval_id": str(approval_id),
        }
        step = await self.db.get(StepRun, step_id)
        if step:
            step.status = StepStatus.WAITING_APPROVAL.value
            step.approval_id = approval_id
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event(
                "run.waiting_approval",
                {"run_id": str(run_id), "approval_id": str(approval_id)},
            )
        return run

    async def resume_after_approval(
        self, run_id: uuid.UUID, *, approved: bool, output: Any = None
    ) -> TaskRun:
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        checkpoint = run.checkpoint or {}
        step_id = checkpoint.get("step_id")
        if step_id:
            step = await self.db.get(StepRun, uuid.UUID(step_id))
            if step:
                if approved:
                    step.status = StepStatus.COMPLETED.value
                    step.output_data = output
                else:
                    step.status = StepStatus.FAILED.value
                    step.error = "approval_denied"

        if not approved:
            return await self.mark_failed(run_id, "approval_denied", retry=False)

        run.checkpoint = None
        run.status = RunStatus.EXECUTING.value
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event("run.resumed", {"run_id": str(run_id)})
        return run

    async def create_wait_token(
        self,
        *,
        run_id: uuid.UUID,
        step_id: uuid.UUID | None = None,
        timeout_seconds: int | None = None,
        data: dict | None = None,
    ) -> WaitToken:
        timeout_at = None
        if timeout_seconds:
            timeout_at = _utcnow() + timedelta(seconds=timeout_seconds)
        token = WaitToken(
            run_id=run_id,
            step_id=step_id,
            status="pending",
            timeout_at=timeout_at,
            data=data or {},
        )
        self.db.add(token)
        run = await self.get_run(run_id)
        if run:
            run.status = RunStatus.WAITING.value
        await self.db.commit()
        await self.db.refresh(token)
        if self.queue:
            await self.queue.publish_event(
                "wait.created", {"run_id": str(run_id), "token_id": str(token.id)}
            )
        return token

    async def complete_wait_token(
        self, token_id: uuid.UUID, data: dict | None = None
    ) -> WaitToken:
        token = await self.db.get(WaitToken, token_id)
        if not token:
            raise ValueError("Wait token not found")
        token.status = "completed"
        token.completed_at = _utcnow()
        if data:
            token.data = {**(token.data or {}), **data}
        run = await self.get_run(token.run_id)
        if run and run.status == RunStatus.WAITING.value:
            run.status = RunStatus.QUEUED.value
            if self.queue:
                await self.queue.enqueue(
                    run_id=run.id, task_id=run.task_id, priority=run.priority
                )
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event(
                "wait.completed", {"run_id": str(token.run_id), "token_id": str(token_id)}
            )
        return token

    async def create_schedule(
        self,
        *,
        task_id: str,
        cron: str,
        timezone: str = "UTC",
        payload: dict | None = None,
        active: bool = True,
        deduplication_key: str | None = None,
    ) -> Schedule:
        if not croniter.is_valid(cron):
            raise ValueError(f"Invalid cron expression: {cron}")
        sched = Schedule(
            task_id=task_id,
            cron=cron,
            timezone=timezone,
            payload_template=payload or {},
            active=active,
            deduplication_key=deduplication_key,
            next_run_at=self._next_cron(cron),
        )
        self.db.add(sched)
        await self.db.commit()
        await self.db.refresh(sched)
        return sched

    async def list_schedules(self, task_id: str | None = None) -> list[Schedule]:
        q = select(Schedule).order_by(Schedule.created_at.desc())
        if task_id:
            q = q.where(Schedule.task_id == task_id)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def tick_schedules(self) -> list[TaskRun]:
        now = _utcnow()
        result = await self.db.execute(
            select(Schedule).where(
                Schedule.active.is_(True),
                Schedule.next_run_at <= now,
            )
        )
        schedules = list(result.scalars().all())
        runs = []
        for sched in schedules:
            idem = sched.deduplication_key or f"schedule:{sched.id}:{sched.next_run_at.isoformat()}"
            run = await self.trigger(
                task_id=sched.task_id,
                payload=sched.payload_template,
                idempotency_key=idem,
                tags=["scheduled"],
                metadata={"schedule_id": str(sched.id)},
            )
            runs.append(run)
            sched.last_run_at = now
            sched.next_run_at = self._next_cron(sched.cron, base=now)
        if schedules:
            await self.db.commit()
        return runs

    async def promote_delayed_runs(self) -> list[TaskRun]:
        now = _utcnow()
        result = await self.db.execute(
            select(TaskRun).where(
                TaskRun.status == RunStatus.DELAYED.value,
                TaskRun.delay_until <= now,
            )
        )
        runs = list(result.scalars().all())
        for run in runs:
            run.status = RunStatus.QUEUED.value
            if self.queue:
                await self.queue.enqueue(
                    run_id=run.id, task_id=run.task_id, priority=run.priority
                )
        if runs:
            await self.db.commit()
        return runs

    async def execute_run(self, run_id: uuid.UUID, redis: Any) -> TaskRun:
        """Execute a queued run (called by the run queue worker)."""
        from warden.orchestrator.executor import RunExecutor

        executor = RunExecutor(self.db, redis, queue=self.queue)
        return await executor.execute(run_id)

    async def expire_stale_runs(self) -> int:
        now = _utcnow()
        result = await self.db.execute(
            select(TaskRun, TaskDefinition)
            .join(TaskDefinition, TaskRun.task_id == TaskDefinition.id)
            .where(TaskRun.status.in_([RunStatus.EXECUTING.value, RunStatus.QUEUED.value]))
        )
        count = 0
        for run, task in result.all():
            ttl = task.ttl_seconds
            if ttl and run.created_at and (now - run.created_at).total_seconds() > ttl:
                run.status = RunStatus.EXPIRED.value
                run.finished_at = now
                count += 1
        if count:
            await self.db.commit()
        return count

    async def expire_long_running_runs(self) -> int:
        """Mark executing runs that exceed max_duration_seconds as timed_out."""
        now = _utcnow()
        result = await self.db.execute(
            select(TaskRun, TaskDefinition)
            .join(TaskDefinition, TaskRun.task_id == TaskDefinition.id)
            .where(TaskRun.status == RunStatus.EXECUTING.value)
        )
        count = 0
        for run, task in result.all():
            max_dur = task.max_duration_seconds
            if not max_dur or not run.started_at:
                continue
            if (now - run.started_at).total_seconds() > max_dur:
                run.status = RunStatus.TIMED_OUT.value
                run.error = "max_duration_exceeded"
                run.finished_at = now
                count += 1
                if self.queue:
                    await self.queue.publish_event(
                        "run.timed_out", {"run_id": str(run.id), "error": run.error}
                    )
        if count:
            await self.db.commit()
        return count

    async def expire_wait_tokens(self) -> int:
        """Fail runs blocked on wait tokens past their timeout."""
        now = _utcnow()
        result = await self.db.execute(
            select(WaitToken).where(
                WaitToken.status == "pending",
                WaitToken.timeout_at.is_not(None),
                WaitToken.timeout_at <= now,
            )
        )
        tokens = list(result.scalars().all())
        count = 0
        for token in tokens:
            token.status = "expired"
            run = await self.get_run(token.run_id)
            if run and run.status == RunStatus.WAITING.value:
                run.status = RunStatus.TIMED_OUT.value
                run.error = "wait_token_timeout"
                run.finished_at = now
                step = await self.db.get(StepRun, token.step_id) if token.step_id else None
                if step:
                    step.status = StepStatus.FAILED.value
                    step.error = "wait_token_timeout"
                count += 1
                if self.queue:
                    await self.queue.publish_event(
                        "run.timed_out",
                        {"run_id": str(run.id), "token_id": str(token.id)},
                    )
        if tokens:
            await self.db.commit()
        return count

    async def mark_stale_executing_as_crashed(self, *, stale_seconds: int = 300) -> int:
        """Mark executing runs with no recent heartbeat as crashed."""
        now = _utcnow()
        cutoff = now - timedelta(seconds=stale_seconds)
        result = await self.db.execute(
            select(TaskRun).where(
                TaskRun.status == RunStatus.EXECUTING.value,
                TaskRun.started_at.is_not(None),
                TaskRun.started_at < cutoff,
            )
        )
        runs = list(result.scalars().all())
        count = 0
        for run in runs:
            meta = run.run_metadata or {}
            heartbeat = meta.get("last_heartbeat_at")
            if heartbeat:
                try:
                    hb = datetime.fromisoformat(heartbeat.replace("Z", "+00:00"))
                    if hb >= cutoff:
                        continue
                except ValueError:
                    pass
            run.status = RunStatus.CRASHED.value
            run.error = "worker_lost"
            run.finished_at = now
            count += 1
            if self.queue:
                await self.queue.publish_event("run.crashed", {"run_id": str(run.id)})
        if count:
            await self.db.commit()
        return count

    async def touch_run_heartbeat(self, run_id: uuid.UUID) -> None:
        run = await self.get_run(run_id)
        if not run:
            return
        run.run_metadata = {
            **(run.run_metadata or {}),
            "last_heartbeat_at": _utcnow().isoformat(),
        }
        await self.db.commit()

    async def register_event_trigger(
        self,
        *,
        event_name: str,
        task_id: str,
        filter: dict | None = None,
        payload_template: dict | None = None,
        active: bool = True,
    ) -> EventTrigger:
        task = await self.get_task(task_id)
        if not task:
            raise ValueError(f"Task not found: {task_id}")
        trigger = EventTrigger(
            event_name=event_name,
            task_id=task_id,
            filter=filter or {},
            payload_template=payload_template or {},
            active=active,
        )
        self.db.add(trigger)
        await self.db.commit()
        await self.db.refresh(trigger)
        return trigger

    async def list_event_triggers(
        self, *, event_name: str | None = None, task_id: str | None = None
    ) -> list[EventTrigger]:
        q = select(EventTrigger).order_by(EventTrigger.created_at.desc())
        if event_name:
            q = q.where(EventTrigger.event_name == event_name)
        if task_id:
            q = q.where(EventTrigger.task_id == task_id)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def delete_event_trigger(self, trigger_id: uuid.UUID) -> None:
        trigger = await self.db.get(EventTrigger, trigger_id)
        if not trigger:
            raise ValueError("Event trigger not found")
        await self.db.delete(trigger)
        await self.db.commit()

    @staticmethod
    def _event_matches_filter(event_payload: dict, filter: dict) -> bool:
        if not filter:
            return True
        for key, expected in filter.items():
            if event_payload.get(key) != expected:
                return False
        return True

    async def handle_event(
        self,
        *,
        event_name: str,
        payload: dict | None = None,
        agent_id: uuid.UUID | None = None,
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> list[TaskRun]:
        result = await self.db.execute(
            select(EventTrigger).where(
                EventTrigger.event_name == event_name,
                EventTrigger.active.is_(True),
            )
        )
        triggers = list(result.scalars().all())
        if not triggers:
            raise ValueError(f"No active triggers for event: {event_name}")

        event_payload = payload or {}
        runs: list[TaskRun] = []
        for trig in triggers:
            if not self._event_matches_filter(event_payload, trig.filter or {}):
                continue
            merged_payload = {**(trig.payload_template or {}), **event_payload}
            idem = event_payload.get("idempotency_key") or f"event:{event_name}:{trig.id}"
            runs.append(
                await self.trigger(
                    task_id=trig.task_id,
                    payload=merged_payload,
                    agent_id=agent_id,
                    idempotency_key=idem,
                    tags=["event", event_name, *(tags or [])],
                    metadata={**(metadata or {}), "event_name": event_name, "trigger_id": str(trig.id)},
                )
            )
        if not runs:
            raise ValueError(f"No triggers matched filter for event: {event_name}")
        return runs

    async def advance_run(
        self,
        run_id: uuid.UUID,
        *,
        policy_engine: PolicyEngine,
        approvals: ApprovalService,
        agent_id: uuid.UUID | None = None,
    ) -> TaskRun:
        """Execute pending steps until wait, approval, failure, or completion."""
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")
        if RunStatus(run.status).is_terminal:
            return run
        if run.status in {RunStatus.WAITING.value, RunStatus.WAITING_APPROVAL.value}:
            return run

        task = await self.get_task(run.task_id)
        if not task:
            raise ValueError(f"Task not found: {run.task_id}")

        queue_name = run.queue_name or (task.queue_config or {}).get("name", "default")
        concurrency_limit = int((task.queue_config or {}).get("concurrency_limit", 10))

        if self.queue and await self.queue.is_queue_paused(queue_name):
            return run

        acquired = True
        if self.queue and run.status == RunStatus.QUEUED.value:
            acquired = await self.queue.acquire_concurrency(queue_name, concurrency_limit)
            if not acquired:
                return run

        if run.status == RunStatus.QUEUED.value:
            await self.mark_executing(run_id)

        result = await self.db.execute(
            select(StepRun)
            .where(StepRun.run_id == run_id)
            .order_by(StepRun.step_index)
        )
        steps = list(result.scalars().all())
        effective_agent = agent_id or run.agent_id

        run_output: list[dict] = []
        for step in steps:
            if step.status == StepStatus.COMPLETED.value:
                if step.output_data:
                    run_output.append(
                        {"step": step.step_name, "output": step.output_data}
                    )
                continue
            if step.status in {StepStatus.FAILED.value, StepStatus.SKIPPED.value}:
                continue

            run = await self.execute_step(
                run_id,
                step,
                policy_engine=policy_engine,
                approvals=approvals,
                agent_id=effective_agent,
            )
            if run.status != RunStatus.EXECUTING.value:
                if acquired and self.queue:
                    await self.queue.release_concurrency(queue_name)
                return run

        if acquired and self.queue:
            await self.queue.release_concurrency(queue_name)
        return await self.mark_completed(run_id, output=run_output)

    async def execute_step(
        self,
        run_id: uuid.UUID,
        step: StepRun,
        *,
        policy_engine: PolicyEngine,
        approvals: ApprovalService,
        agent_id: uuid.UUID | None = None,
    ) -> TaskRun:
        """Gate a single step through Warden policy via Action creation."""
        run = await self.get_run(run_id)
        if not run:
            raise ValueError("Run not found")

        step_def = step.input_data or {}
        step_type = step_def.get("type", "action")

        if step_type == "wait":
            step.status = StepStatus.EXECUTING.value
            await self.create_wait_token(
                run_id=run_id,
                step_id=step.id,
                timeout_seconds=step_def.get("timeout_seconds"),
                data=step_def.get("data"),
            )
            await self.db.commit()
            return run

        action_type = step_def.get("action_type") or step_def.get("action")
        if not action_type:
            step.status = StepStatus.FAILED.value
            step.error = "missing action_type"
            return await self.mark_failed(run_id, step.error, retry=False)

        if not agent_id:
            step.status = StepStatus.FAILED.value
            step.error = "missing agent_id"
            return await self.mark_failed(run_id, step.error, retry=False)

        step.status = StepStatus.EXECUTING.value
        action_payload = {
            **(run.payload or {}),
            **step_def.get("payload", {}),
            "run_id": str(run_id),
            "step_id": str(step.id),
            "step_index": step.step_index,
            "step_name": step.step_name,
        }

        action = Action(
            agent_id=agent_id,
            type=action_type,
            payload=action_payload,
            target=step_def.get("target"),
            value=step_def.get("value"),
            data_sensitivity=step_def.get("data_sensitivity"),
            trace_id=run.trace_id,
            reasoning=step_def.get("reasoning"),
            idempotency_key=f"run:{run_id}:step:{step.step_index}",
        )
        self.db.add(action)
        await self.db.flush()

        attributes = {
            "action": action_type,
            **action_payload,
            "data_sensitivity": action.data_sensitivity,
            "agent_id": str(agent_id),
        }
        evaluation = policy_engine.evaluate(attributes)
        action.risk_score = evaluation.risk_score
        action.decision = evaluation.decision.value
        step.action_id = action.id

        ledger = AuditLedger(self.db)
        await ledger.append(
            event_type="action.proposed",
            action_id=action.id,
            actor=str(agent_id),
            payload={
                "action_id": str(action.id),
                "type": action_type,
                "payload": action_payload,
                "trace_id": run.trace_id,
                "run_id": str(run_id),
            },
        )
        await ledger.append(
            event_type="policy.evaluated",
            action_id=action.id,
            actor="policy_engine",
            policy_version=evaluation.policy_version,
            payload={
                "decision": evaluation.decision.value,
                "reason": evaluation.reason,
                "risk_score": evaluation.risk_score,
            },
        )

        if evaluation.decision == Decision.BLOCK:
            step.status = StepStatus.FAILED.value
            step.error = evaluation.reason
            return await self.mark_failed(run_id, evaluation.reason, retry=False)

        if evaluation.decision == Decision.REQUIRE_APPROVAL:
            approval = await approvals.create_request(
                action_id=action.id,
                approvers=evaluation.approvers,
                timeout=evaluation.timeout,
                on_timeout=evaluation.on_timeout,
            )
            return await self.mark_waiting_approval(run_id, step.id, approval.id)

        step.status = StepStatus.COMPLETED.value
        step.output_data = {
            "decision": evaluation.decision.value,
            "action_id": str(action.id),
            "reason": evaluation.reason,
        }
        await self.db.commit()
        if self.queue:
            await self.queue.publish_event(
                "step.completed",
                {
                    "run_id": str(run_id),
                    "step_id": str(step.id),
                    "action_id": str(action.id),
                },
            )
        return run

    async def get_schedule(self, schedule_id: uuid.UUID) -> Schedule | None:
        return await self.db.get(Schedule, schedule_id)

    async def update_schedule(
        self,
        schedule_id: uuid.UUID,
        *,
        cron: str | None = None,
        timezone: str | None = None,
        payload: dict | None = None,
        active: bool | None = None,
        deduplication_key: str | None = None,
    ) -> Schedule:
        sched = await self.get_schedule(schedule_id)
        if not sched:
            raise ValueError("Schedule not found")
        if cron is not None:
            if not croniter.is_valid(cron):
                raise ValueError(f"Invalid cron expression: {cron}")
            sched.cron = cron
            sched.next_run_at = self._next_cron(cron)
        if timezone is not None:
            sched.timezone = timezone
        if payload is not None:
            sched.payload_template = payload
        if active is not None:
            sched.active = active
        if deduplication_key is not None:
            sched.deduplication_key = deduplication_key
        await self.db.commit()
        await self.db.refresh(sched)
        return sched

    async def delete_schedule(self, schedule_id: uuid.UUID) -> None:
        sched = await self.get_schedule(schedule_id)
        if not sched:
            raise ValueError("Schedule not found")
        await self.db.delete(sched)
        await self.db.commit()

    @staticmethod
    def _next_cron(cron: str, base: datetime | None = None) -> datetime:
        base = base or _utcnow()
        return croniter(cron, base).get_next(datetime)

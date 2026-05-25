import asyncio
import json
import uuid
from collections import defaultdict
from datetime import datetime
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from warden.api.deps import (
    get_approval_service,
    get_kill_switch,
    get_policy_engine,
    get_rate_limiter,
    get_redis,
    set_policy_engine,
)
from warden.memory.service import MemoryService
from warden.api.schemas import (
    ActionOutcomeRequest,
    ActionOutcomeResponse,
    ActionRequest,
    ActionResponse,
    ActionSummary,
    AgentSummary,
    ApprovalDecideRequest,
    ApprovalDecideResponse,
    ApprovalDetail,
    ApprovalSummary,
    AuditEventSummary,
    AuditVerifyResponse,
    BatchActionItem,
    BatchActionRequest,
    BatchActionResponse,
    DashboardStats,
    KillSwitchStatus,
    PolicyDocument,
    PolicyEvaluateRequest,
    PolicyEvaluateResponse,
    PolicyRuleSchema,
    RateLimitStatus,
    TraceNode,
)
from warden.approvals.channels.slack import notify_approval_requested
from warden.approvals.service import APPROVAL_CHANNEL, ApprovalService
from warden.db.models import (
    Action,
    Agent,
    AgentEnvironment,
    AgentStatus,
    ApprovalRequest,
    ApprovalStatus,
    AuditEvent,
)
from warden.db.session import get_session
from warden.killswitch.service import KillSwitchService
from warden.ledger.service import AuditLedger
from warden.policy import rules_from_dict, rules_to_dict
from warden.policy.engine import Decision, PolicyEngine
from warden.ratelimit.service import RateLimitService

router = APIRouter(prefix="/v1")


def _approval_summary(request: ApprovalRequest, action: Action | None = None) -> ApprovalSummary:
    return ApprovalSummary(
        id=request.id,
        action_id=request.action_id,
        status=request.status,
        assignee_role=request.assignee_role,
        channel=request.channel,
        expires_at=request.expires_at,
        created_at=request.created_at,
        action_type=action.type if action else None,
        action_payload=action.payload if action else None,
        risk_score=action.risk_score if action else None,
        reasoning=action.reasoning if action else None,
        callback_url=request.callback_url,
        callback_status=request.callback_status,
    )


def _action_summary(action: Action) -> ActionSummary:
    return ActionSummary(
        id=action.id,
        agent_id=action.agent_id,
        type=action.type,
        payload=action.payload,
        decision=action.decision,
        risk_score=action.risk_score,
        trace_id=action.trace_id,
        parent_trace_id=action.parent_trace_id,
        session_id=action.session_id,
        reasoning=action.reasoning,
        proposed_at=action.proposed_at,
    )


@router.get("/dashboard/stats", response_model=DashboardStats)
async def dashboard_stats(
    session: AsyncSession = Depends(get_session),
    approvals: ApprovalService = Depends(get_approval_service),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
    redis: aioredis.Redis = Depends(get_redis),
) -> DashboardStats:
    pending = await approvals.list_pending(limit=1000)
    agent_count = await session.scalar(select(func.count()).select_from(Agent))
    action_count = await session.scalar(select(func.count()).select_from(Action))
    avg_risk = await session.scalar(select(func.avg(Action.risk_score)))
    ledger = AuditLedger(session)
    valid, audit_count = await ledger.verify_integrity()
    ks = await kill_switch.get_status()

    rate_limit_keys = []
    async for key in redis.scan_iter(match="warden:ratelimit:agent:*"):
        rate_limit_keys.append(key)

    await session.commit()
    return DashboardStats(
        pending_approvals=len(pending),
        total_agents=agent_count or 0,
        total_actions=action_count or 0,
        audit_events=audit_count,
        chain_valid=valid,
        kill_switch_active=ks["active"],
        global_halt=ks["global_halt"],
        quarantined_count=len(ks["quarantined_agents"]),
        avg_risk_score=float(avg_risk or 0.0),
        rate_limited_agents=len(rate_limit_keys),
    )


@router.get("/agents", response_model=list[AgentSummary])
async def list_agents(
    session: AsyncSession = Depends(get_session),
    rate_limiter: RateLimitService = Depends(get_rate_limiter),
    limit: int = 100,
) -> list[AgentSummary]:
    result = await session.execute(select(Agent).order_by(Agent.created_at.desc()).limit(limit))
    agents = result.scalars().all()
    summaries = []
    for agent in agents:
        count = await session.scalar(
            select(func.count()).select_from(Action).where(Action.agent_id == agent.id)
        )
        rl = await rate_limiter.status(agent.id)
        summaries.append(
            AgentSummary(
                id=agent.id,
                name=agent.name,
                environment=agent.environment.value,
                status=agent.status.value,
                identity_key=agent.identity_key,
                scopes=agent.scopes or [],
                created_at=agent.created_at,
                action_count=count or 0,
                rate_limit_count=rl.count,
                rate_limit_limit=rl.limit,
            )
        )
    return summaries


@router.get("/agents/{agent_id}", response_model=AgentSummary)
async def get_agent(
    agent_id: UUID,
    session: AsyncSession = Depends(get_session),
    rate_limiter: RateLimitService = Depends(get_rate_limiter),
) -> AgentSummary:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    count = await session.scalar(
        select(func.count()).select_from(Action).where(Action.agent_id == agent.id)
    )
    rl = await rate_limiter.status(agent.id)
    return AgentSummary(
        id=agent.id,
        name=agent.name,
        environment=agent.environment.value,
        status=agent.status.value,
        identity_key=agent.identity_key,
        scopes=agent.scopes or [],
        created_at=agent.created_at,
        action_count=count or 0,
        rate_limit_count=rl.count,
        rate_limit_limit=rl.limit,
    )


@router.get("/agents/{agent_id}/actions", response_model=list[ActionSummary])
async def list_agent_actions(
    agent_id: UUID,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
) -> list[ActionSummary]:
    result = await session.execute(
        select(Action)
        .where(Action.agent_id == agent_id)
        .order_by(Action.proposed_at.desc())
        .limit(limit)
    )
    return [_action_summary(a) for a in result.scalars().all()]


@router.get("/agents/{agent_id}/ratelimit", response_model=RateLimitStatus)
async def get_agent_rate_limit(
    agent_id: UUID,
    rate_limiter: RateLimitService = Depends(get_rate_limiter),
) -> RateLimitStatus:
    rl = await rate_limiter.status(agent_id)
    return RateLimitStatus(
        agent_id=agent_id,
        count=rl.count,
        limit=rl.limit,
        window_seconds=rl.window_seconds,
        allowed=rl.allowed,
    )


@router.delete("/agents/{agent_id}/ratelimit")
async def reset_agent_rate_limit(
    agent_id: UUID,
    rate_limiter: RateLimitService = Depends(get_rate_limiter),
) -> dict:
    await rate_limiter.reset(agent_id)
    return {"status": "reset", "agent_id": str(agent_id)}


@router.get("/traces", response_model=list[TraceNode])
async def list_traces(
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
) -> list[TraceNode]:
    result = await session.execute(
        select(Action)
        .where(Action.trace_id.is_not(None))
        .order_by(Action.proposed_at.desc())
        .limit(limit * 10)
    )
    actions = list(result.scalars().all())

    grouped: dict[str, list[Action]] = defaultdict(list)
    for action in actions:
        grouped[action.trace_id].append(action)

    nodes: list[TraceNode] = []
    for trace_id, group in list(grouped.items())[:limit]:
        group_sorted = sorted(group, key=lambda a: a.proposed_at)
        decisions: dict[str, int] = defaultdict(int)
        risk_total = 0.0
        for a in group_sorted:
            if a.decision:
                decisions[a.decision] += 1
            if a.risk_score:
                risk_total += a.risk_score
        nodes.append(
            TraceNode(
                trace_id=trace_id,
                agent_id=group_sorted[0].agent_id,
                actions=[_action_summary(a) for a in group_sorted],
                started_at=group_sorted[0].proposed_at,
                ended_at=group_sorted[-1].proposed_at,
                total_risk=round(risk_total, 3),
                decisions=dict(decisions),
            )
        )

    nodes.sort(key=lambda n: n.started_at, reverse=True)
    return nodes


@router.get("/traces/{trace_id}", response_model=TraceNode)
async def get_trace(
    trace_id: str,
    session: AsyncSession = Depends(get_session),
) -> TraceNode:
    result = await session.execute(
        select(Action).where(Action.trace_id == trace_id).order_by(Action.proposed_at)
    )
    actions = list(result.scalars().all())
    if not actions:
        raise HTTPException(status_code=404, detail="Trace not found")

    decisions: dict[str, int] = defaultdict(int)
    risk_total = 0.0
    for a in actions:
        if a.decision:
            decisions[a.decision] += 1
        if a.risk_score:
            risk_total += a.risk_score

    return TraceNode(
        trace_id=trace_id,
        agent_id=actions[0].agent_id,
        actions=[_action_summary(a) for a in actions],
        started_at=actions[0].proposed_at,
        ended_at=actions[-1].proposed_at,
        total_risk=round(risk_total, 3),
        decisions=dict(decisions),
    )


@router.get("/audit/events", response_model=list[AuditEventSummary])
async def list_audit_events(
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
    offset: int = 0,
    event_type: str | None = None,
    action_id: UUID | None = None,
) -> list[AuditEventSummary]:
    query = select(AuditEvent).order_by(AuditEvent.seq.desc()).offset(offset).limit(limit)
    if event_type:
        query = query.where(AuditEvent.event_type == event_type)
    if action_id:
        query = query.where(AuditEvent.action_id == action_id)
    result = await session.execute(query)
    events = result.scalars().all()
    return [
        AuditEventSummary(
            id=e.id,
            seq=e.seq,
            action_id=e.action_id,
            event_type=e.event_type,
            actor=e.actor,
            policy_version=e.policy_version,
            payload_snapshot=e.payload_snapshot,
            prev_hash=e.prev_hash,
            hash=e.hash,
            created_at=e.created_at,
        )
        for e in events
    ]


@router.get("/policies/current", response_model=PolicyDocument)
async def get_current_policy(
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> PolicyDocument:
    return PolicyDocument(
        version=policy_engine.version,
        rules=[PolicyRuleSchema(**r) for r in rules_to_dict(policy_engine.rules)],
    )


@router.put("/policies/current", response_model=PolicyDocument)
async def update_current_policy(
    body: PolicyDocument,
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> PolicyDocument:
    rules = rules_from_dict([r.model_dump() for r in body.rules])
    engine = PolicyEngine(rules=rules, version=body.version)
    set_policy_engine(engine)
    return PolicyDocument(
        version=engine.version,
        rules=[PolicyRuleSchema(**r) for r in rules_to_dict(engine.rules)],
    )


@router.get("/killswitch/status", response_model=KillSwitchStatus)
async def killswitch_status(
    kill_switch: KillSwitchService = Depends(get_kill_switch),
) -> KillSwitchStatus:
    status = await kill_switch.get_status()
    return KillSwitchStatus(**status)


async def _evaluate_and_persist(
    *,
    body: ActionRequest,
    session: AsyncSession,
    policy_engine: PolicyEngine,
    approvals: ApprovalService,
) -> tuple[Action, ActionResponse]:
    trace_id = body.trace_id or str(uuid.uuid4())

    action = Action(
        agent_id=body.agent_id,
        type=body.type,
        payload=body.payload,
        target=body.target,
        value=body.value,
        data_sensitivity=body.data_sensitivity,
        trace_id=trace_id,
        parent_trace_id=body.parent_trace_id,
        session_id=body.session_id,
        reasoning=body.reasoning,
        idempotency_key=body.idempotency_key,
    )
    session.add(action)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        existing = await session.execute(
            select(Action).where(
                Action.agent_id == body.agent_id,
                Action.idempotency_key == body.idempotency_key,
            )
        )
        prior = existing.scalar_one()
        approval_id = None
        if prior.decision == Decision.REQUIRE_APPROVAL.value:
            approval_res = await session.execute(
                select(ApprovalRequest).where(ApprovalRequest.action_id == prior.id)
            )
            approval = approval_res.scalar_one_or_none()
            if approval:
                approval_id = approval.id
        return prior, ActionResponse(
            action_id=prior.id,
            decision=Decision(prior.decision or "log_only"),
            approval_id=approval_id,
            message="Idempotent replay — original decision returned",
            risk_score=prior.risk_score,
            trace_id=prior.trace_id,
            idempotent_replay=True,
        )

    attributes = {
        "action": body.type,
        **body.payload,
        "data_sensitivity": body.data_sensitivity,
        "agent_id": str(body.agent_id),
    }
    if body.memory_refs:
        trust_scores = [r.trust_score for r in body.memory_refs if r.trust_score is not None]
        if trust_scores:
            attributes["trust_score"] = min(trust_scores)
        attributes["memory_ref_count"] = len(body.memory_refs)

    evaluation = policy_engine.evaluate(attributes)

    action.risk_score = evaluation.risk_score
    action.decision = evaluation.decision.value

    if body.memory_refs:
        memory = MemoryService(session)
        await memory.link_memory_to_action(
            action_id=action.id,
            refs=[r.model_dump() for r in body.memory_refs],
        )
        if body.session_id:
            await memory.ensure_session(session_id=body.session_id, agent_id=body.agent_id)

    ledger = AuditLedger(session)
    await ledger.append(
        event_type="action.proposed",
        action_id=action.id,
        actor=str(body.agent_id),
        payload={
            "action_id": str(action.id),
            "type": body.type,
            "payload": body.payload,
            "trace_id": trace_id,
            "parent_trace_id": body.parent_trace_id,
            "session_id": body.session_id,
            "reasoning": body.reasoning,
            "memory_refs": [r.model_dump(mode="json") for r in body.memory_refs],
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
            "approvers": evaluation.approvers,
            "timeout": evaluation.timeout,
            "on_timeout": evaluation.on_timeout,
            "risk_score": evaluation.risk_score,
            "risk_tier": evaluation.risk_tier,
        },
    )

    if evaluation.decision == Decision.REQUIRE_APPROVAL:
        approval = await approvals.create_request(
            action_id=action.id,
            approvers=evaluation.approvers,
            timeout=evaluation.timeout,
            on_timeout=evaluation.on_timeout,
            callback_url=body.callback_url,
            callback_secret=body.callback_secret,
        )
        try:
            await notify_approval_requested(
                approval_id=str(approval.id),
                action_type=body.type,
                action_payload=body.payload,
                approvers=evaluation.approvers,
                expires_at=approval.expires_at.isoformat() if approval.expires_at else "",
            )
        except Exception:
            pass

        return action, ActionResponse(
            action_id=action.id,
            decision=evaluation.decision,
            approval_id=approval.id,
            message=(
                f"Approval required from: {', '.join(evaluation.approvers) or 'default approvers'}. "
                f"Expires in {evaluation.timeout or '15m'}."
            ),
            risk_score=evaluation.risk_score,
            risk_tier=evaluation.risk_tier,
            policy_version=evaluation.policy_version,
            trace_id=trace_id,
        )

    return action, ActionResponse(
        action_id=action.id,
        decision=evaluation.decision,
        message=evaluation.reason,
        risk_score=evaluation.risk_score,
        risk_tier=evaluation.risk_tier,
        policy_version=evaluation.policy_version,
        trace_id=trace_id,
    )


@router.post("/actions/request", response_model=ActionResponse)
async def request_action(
    body: ActionRequest,
    session: AsyncSession = Depends(get_session),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
    policy_engine: PolicyEngine = Depends(get_policy_engine),
    approvals: ApprovalService = Depends(get_approval_service),
    rate_limiter: RateLimitService = Depends(get_rate_limiter),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ActionResponse:
    """Evaluate an action against policy and record in the audit ledger."""
    if await kill_switch.is_halted(body.agent_id):
        raise HTTPException(status_code=403, detail="Agent or system is halted by kill switch")

    if idempotency_key and not body.idempotency_key:
        body.idempotency_key = idempotency_key

    rl = await rate_limiter.check(body.agent_id)
    if not rl.allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "rate_limited",
                "limit": rl.limit,
                "window_seconds": rl.window_seconds,
                "retry_after": rl.retry_after,
            },
            headers={"Retry-After": str(int(rl.retry_after or 1))},
        )

    agent = await session.get(Agent, body.agent_id)
    if agent is None:
        agent = Agent(
            id=body.agent_id,
            name=f"agent-{str(body.agent_id)[:8]}",
            identity_key=str(body.agent_id),
            environment=AgentEnvironment.STAGING,
            status=AgentStatus.ACTIVE,
        )
        session.add(agent)
    elif agent.status == AgentStatus.QUARANTINED:
        raise HTTPException(status_code=403, detail="Agent is quarantined")

    _, response = await _evaluate_and_persist(
        body=body,
        session=session,
        policy_engine=policy_engine,
        approvals=approvals,
    )
    response.rate_limit_remaining = rl.limit - rl.count
    await session.commit()
    return response


@router.post("/actions/batch-evaluate", response_model=BatchActionResponse)
async def batch_evaluate_actions(
    body: BatchActionRequest,
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> BatchActionResponse:
    """Dry-run an entire plan — risk-aggregate before committing any action."""
    items: list[BatchActionItem] = []
    blocked = 0
    approval = 0
    total_risk = 0.0

    for idx, action in enumerate(body.actions):
        attrs = {
            "action": action.type,
            **action.payload,
            "data_sensitivity": action.data_sensitivity,
            "agent_id": str(action.agent_id),
        }
        ev = policy_engine.evaluate(attrs)
        items.append(
            BatchActionItem(
                index=idx,
                decision=ev.decision,
                risk_score=ev.risk_score,
                risk_tier=ev.risk_tier,
                reason=ev.reason,
                approvers=ev.approvers,
            )
        )
        total_risk += ev.risk_score
        if ev.decision == Decision.BLOCK:
            blocked += 1
            if body.halt_on_block:
                break
        if ev.decision == Decision.REQUIRE_APPROVAL:
            approval += 1

    return BatchActionResponse(
        items=items,
        aggregate_risk=round(total_risk, 3),
        blocked_count=blocked,
        approval_required_count=approval,
    )


@router.post("/actions/{action_id}/outcome", response_model=ActionOutcomeResponse)
async def report_outcome(
    action_id: UUID,
    body: ActionOutcomeRequest,
    session: AsyncSession = Depends(get_session),
) -> ActionOutcomeResponse:
    """Close the audit loop after an allowed action executes."""
    action = await session.get(Action, action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Action not found")

    ledger = AuditLedger(session)
    await ledger.append(
        event_type="action.outcome",
        action_id=action_id,
        actor=str(action.agent_id),
        payload={
            "success": body.success,
            "result": body.result,
            "error": body.error,
            "latency_ms": body.latency_ms,
        },
    )
    await session.commit()
    return ActionOutcomeResponse(action_id=action_id, recorded=True)


@router.get("/approvals", response_model=list[ApprovalSummary])
async def list_approvals(
    role: str | None = None,
    status: str | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_session),
    approvals: ApprovalService = Depends(get_approval_service),
) -> list[ApprovalSummary]:
    if status == "all":
        requests = await approvals.list_history(limit=limit)
    elif status and status != "pending":
        try:
            filter_status = ApprovalStatus(status)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}") from exc
        requests = await approvals.list_history(status=filter_status, limit=limit)
    elif status == "pending" or status is None:
        requests = await approvals.list_pending(role=role, limit=limit)
    else:
        requests = await approvals.list_history(limit=limit)

    summaries = []
    for request in requests:
        action = await session.get(Action, request.action_id)
        summaries.append(_approval_summary(request, action))
    await session.commit()
    return summaries


@router.get("/approvals/{approval_id}", response_model=ApprovalDetail)
async def check_approval(
    approval_id: UUID,
    session: AsyncSession = Depends(get_session),
    approvals: ApprovalService = Depends(get_approval_service),
) -> ApprovalDetail:
    request = await approvals.get(approval_id)
    if request is None:
        raise HTTPException(status_code=404, detail="Approval not found")

    action = await session.get(Action, request.action_id)
    await session.commit()

    return ApprovalDetail(
        **_approval_summary(request, action).model_dump(),
        decided_by=request.decided_by,
        decided_at=request.decided_at,
        edited_payload=request.edited_payload,
    )


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalDecideResponse)
async def decide_approval(
    approval_id: UUID,
    body: ApprovalDecideRequest,
    session: AsyncSession = Depends(get_session),
    approvals: ApprovalService = Depends(get_approval_service),
    redis: aioredis.Redis = Depends(get_redis),
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> ApprovalDecideResponse:
    try:
        result = await approvals.decide(
            approval_id,
            approved=body.approved,
            decided_by=body.decided_by,
            edited_payload=body.edited_payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    action = await session.get(Action, result.action_id) if result.action_id else None

    # Finalize memory writes after approval
    if action and result.status in (ApprovalStatus.APPROVED, ApprovalStatus.EDITED):
        if action.type.startswith("memory."):
            write_id = action.payload.get("write_request_id")
            if write_id and body.approved:
                memory = MemoryService(session)
                await memory.finalize_approved_write(
                    write_request_id=UUID(write_id),
                    edited_payload=body.edited_payload,
                )

    # Resume orchestrator run when action was gated from a task step
    if action and action.payload.get("run_id"):
        from warden.orchestrator.queue import RunQueue
        from warden.orchestrator.service import OrchestratorService

        orchestrator = OrchestratorService(session, RunQueue(redis))
        approved = result.status in (ApprovalStatus.APPROVED, ApprovalStatus.EDITED)
        await orchestrator.resume_after_approval(
            UUID(action.payload["run_id"]),
            approved=approved,
            output=body.edited_payload or action.payload,
        )
        if approved:
            await orchestrator.advance_run(
                UUID(action.payload["run_id"]),
                policy_engine=policy_engine,
                approvals=approvals,
                agent_id=action.agent_id,
            )

    await session.commit()

    status_msg = {
        ApprovalStatus.APPROVED: "Action approved",
        ApprovalStatus.DENIED: "Action denied",
        ApprovalStatus.EDITED: "Action approved with edits",
    }
    return ApprovalDecideResponse(
        approval_id=result.approval_id,
        status=result.status,
        action_id=result.action_id,
        message=status_msg.get(result.status, result.status.value),
    )


@router.get("/approvals/stream/events")
async def approvals_event_stream(
    request: Request,
    redis: aioredis.Redis = Depends(get_redis),
):
    """Server-Sent Events stream — live approval updates for dashboards & adapters."""

    async def event_generator():
        pubsub = redis.pubsub()
        await pubsub.subscribe(APPROVAL_CHANNEL)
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
                    kind, _, rest = data.partition(":")
                    payload = json.dumps({"raw": data, "kind": kind, "rest": rest})
                    yield f"event: {kind}\ndata: {payload}\n\n"
                now = asyncio.get_event_loop().time()
                if now - last_keepalive > 15:
                    yield 'event: ping\ndata: {"ok":true}\n\n'
                    last_keepalive = now
        finally:
            await pubsub.unsubscribe(APPROVAL_CHANNEL)
            await pubsub.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/policy/evaluate", response_model=PolicyEvaluateResponse)
async def evaluate_policy(
    body: PolicyEvaluateRequest,
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> PolicyEvaluateResponse:
    evaluation = policy_engine.evaluate(body.attributes)
    return PolicyEvaluateResponse(
        decision=evaluation.decision,
        policy_version=evaluation.policy_version,
        reason=evaluation.reason,
        approvers=evaluation.approvers,
        timeout=evaluation.timeout,
        on_timeout=evaluation.on_timeout,
        risk_score=evaluation.risk_score,
        risk_tier=evaluation.risk_tier,
    )


@router.get("/audit/verify", response_model=AuditVerifyResponse)
async def verify_audit_chain(session: AsyncSession = Depends(get_session)) -> AuditVerifyResponse:
    ledger = AuditLedger(session)
    valid, count = await ledger.verify_integrity()
    return AuditVerifyResponse(valid=valid, event_count=count)


@router.post("/killswitch/global")
async def trigger_global_kill_switch(
    session: AsyncSession = Depends(get_session),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
) -> dict:
    await kill_switch.trigger_global(session)
    await session.commit()
    return {"status": "global_halt", "active": True}


@router.post("/killswitch/agents/{agent_id}")
async def trigger_agent_kill_switch(
    agent_id: UUID,
    session: AsyncSession = Depends(get_session),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
) -> dict:
    await kill_switch.trigger_agent(agent_id, session)
    await session.commit()
    return {"status": "quarantined", "agent_id": str(agent_id)}


@router.delete("/killswitch")
async def reset_kill_switch(
    session: AsyncSession = Depends(get_session),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
) -> dict:
    await kill_switch.reset(session)
    await session.commit()
    return {"status": "reset", "active": False}

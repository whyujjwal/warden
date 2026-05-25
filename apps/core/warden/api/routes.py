from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.api.deps import get_approval_service, get_kill_switch, get_policy_engine, set_policy_engine
from warden.api.schemas import (
    ActionOutcomeRequest,
    ActionOutcomeResponse,
    ActionRequest,
    ActionResponse,
    AgentSummary,
    ApprovalDecideRequest,
    ApprovalDecideResponse,
    ApprovalDetail,
    ApprovalSummary,
    AuditEventSummary,
    AuditVerifyResponse,
    DashboardStats,
    KillSwitchStatus,
    PolicyDocument,
    PolicyEvaluateRequest,
    PolicyEvaluateResponse,
    PolicyRuleSchema,
)
from warden.approvals.channels.slack import notify_approval_requested
from warden.approvals.service import ApprovalService
from warden.db.models import Action, Agent, AgentEnvironment, AgentStatus, ApprovalStatus, AuditEvent
from warden.db.session import get_session
from warden.killswitch.service import KillSwitchService
from warden.ledger.service import AuditLedger
from warden.policy.engine import Decision, PolicyEngine
from warden.policy import rules_from_dict, rules_to_dict

router = APIRouter(prefix="/v1")


def _approval_summary(request, action: Action | None = None) -> ApprovalSummary:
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
    )


@router.get("/dashboard/stats", response_model=DashboardStats)
async def dashboard_stats(
    session: AsyncSession = Depends(get_session),
    approvals: ApprovalService = Depends(get_approval_service),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
) -> DashboardStats:
    pending = await approvals.list_pending(limit=1000)
    agent_count = await session.scalar(select(func.count()).select_from(Agent))
    action_count = await session.scalar(select(func.count()).select_from(Action))
    ledger = AuditLedger(session)
    valid, audit_count = await ledger.verify_integrity()
    ks = await kill_switch.get_status()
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
    )


@router.get("/agents", response_model=list[AgentSummary])
async def list_agents(
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
) -> list[AgentSummary]:
    result = await session.execute(select(Agent).order_by(Agent.created_at.desc()).limit(limit))
    agents = result.scalars().all()
    summaries = []
    for agent in agents:
        count = await session.scalar(
            select(func.count()).select_from(Action).where(Action.agent_id == agent.id)
        )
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
            )
        )
    return summaries


@router.get("/agents/{agent_id}", response_model=AgentSummary)
async def get_agent(agent_id: UUID, session: AsyncSession = Depends(get_session)) -> AgentSummary:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    count = await session.scalar(
        select(func.count()).select_from(Action).where(Action.agent_id == agent.id)
    )
    return AgentSummary(
        id=agent.id,
        name=agent.name,
        environment=agent.environment.value,
        status=agent.status.value,
        identity_key=agent.identity_key,
        scopes=agent.scopes or [],
        created_at=agent.created_at,
        action_count=count or 0,
    )


@router.get("/audit/events", response_model=list[AuditEventSummary])
async def list_audit_events(
    session: AsyncSession = Depends(get_session),
    limit: int = 100,
    offset: int = 0,
    event_type: str | None = None,
) -> list[AuditEventSummary]:
    query = select(AuditEvent).order_by(AuditEvent.seq.desc()).offset(offset).limit(limit)
    if event_type:
        query = query.where(AuditEvent.event_type == event_type)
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


@router.post("/actions/request", response_model=ActionResponse)
async def request_action(
    body: ActionRequest,
    session: AsyncSession = Depends(get_session),
    kill_switch: KillSwitchService = Depends(get_kill_switch),
    policy_engine: PolicyEngine = Depends(get_policy_engine),
    approvals: ApprovalService = Depends(get_approval_service),
) -> ActionResponse:
    """Evaluate an action against policy and record in the audit ledger."""
    if await kill_switch.is_halted(body.agent_id):
        raise HTTPException(status_code=403, detail="Agent or system is halted by kill switch")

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

    action = Action(
        agent_id=body.agent_id,
        type=body.type,
        payload=body.payload,
        target=body.target,
        value=body.value,
        data_sensitivity=body.data_sensitivity,
        trace_id=body.trace_id,
    )
    session.add(action)
    await session.flush()

    attributes = {
        "action": body.type,
        **body.payload,
        "data_sensitivity": body.data_sensitivity,
        "agent_id": str(body.agent_id),
    }
    evaluation = policy_engine.evaluate(attributes)

    ledger = AuditLedger(session)
    await ledger.append(
        event_type="action.proposed",
        action_id=action.id,
        actor=str(body.agent_id),
        payload={
            "action_id": str(action.id),
            "type": body.type,
            "payload": body.payload,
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
        },
    )

    if evaluation.decision == Decision.REQUIRE_APPROVAL:
        approval = await approvals.create_request(
            action_id=action.id,
            approvers=evaluation.approvers,
            timeout=evaluation.timeout,
            on_timeout=evaluation.on_timeout,
        )
        await session.commit()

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

        return ActionResponse(
            action_id=action.id,
            decision=evaluation.decision,
            approval_id=approval.id,
            message=(
                f"Approval required from: {', '.join(evaluation.approvers) or 'default approvers'}. "
                f"Expires in {evaluation.timeout or '15m'}."
            ),
        )

    await session.commit()

    if evaluation.decision == Decision.BLOCK:
        return ActionResponse(
            action_id=action.id,
            decision=evaluation.decision,
            message=evaluation.reason,
        )

    return ActionResponse(
        action_id=action.id,
        decision=evaluation.decision,
        message=evaluation.reason,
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
    """Web inbox — pending or historical approval requests."""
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
    """Poll approval status for pause-and-resume flows."""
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
) -> ApprovalDecideResponse:
    """Human approves or denies a pending action."""
    try:
        result = await approvals.decide(
            approval_id,
            approved=body.approved,
            decided_by=body.decided_by,
            edited_payload=body.edited_payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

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


@router.post("/policy/evaluate", response_model=PolicyEvaluateResponse)
async def evaluate_policy(
    body: PolicyEvaluateRequest,
    policy_engine: PolicyEngine = Depends(get_policy_engine),
) -> PolicyEvaluateResponse:
    """Dry-run policy evaluation without persisting."""
    evaluation = policy_engine.evaluate(body.attributes)
    return PolicyEvaluateResponse(
        decision=evaluation.decision,
        policy_version=evaluation.policy_version,
        reason=evaluation.reason,
        approvers=evaluation.approvers,
        timeout=evaluation.timeout,
        on_timeout=evaluation.on_timeout,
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

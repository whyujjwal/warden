"""Memory governance API — TrustAgent-aligned oversight for agent memory."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from warden.api.deps import get_approval_service, get_policy_engine
from warden.db.session import get_session as get_db_session
from warden.db.models import Action
from warden.api.memory_schemas import (
    AssertionSummary,
    EvaluateRetrievalRequest,
    EvaluateRetrievalResponse,
    MemoryWriteRequestBody,
    MemoryWriteResponse,
    RegisterContextRequest,
    RegisterContextResponse,
    SessionCreateRequest,
    SessionSummary,
    VerifyAssertionRequest,
)
from warden.approvals.service import ApprovalService
from warden.db.models import Agent, AgentEnvironment, AgentSession, AgentStatus
from warden.memory.service import MemoryService
from warden.policy.engine import Decision, PolicyEngine

router = APIRouter(prefix="/v1", tags=["memory"])


async def _ensure_agent(session: AsyncSession, agent_id: UUID) -> Agent:
    agent = await session.get(Agent, agent_id)
    if agent is None:
        agent = Agent(
            id=agent_id,
            name=f"agent-{str(agent_id)[:8]}",
            identity_key=str(agent_id),
            environment=AgentEnvironment.STAGING,
            status=AgentStatus.ACTIVE,
        )
        session.add(agent)
        await session.flush()
    return agent


@router.post("/sessions", response_model=SessionSummary)
async def create_session(
    body: SessionCreateRequest,
    session: AsyncSession = Depends(get_db_session),
) -> SessionSummary:
    await _ensure_agent(session, body.agent_id)
    memory = MemoryService(session)
    sid = body.session_id or str(uuid4())
    await memory.ensure_session(session_id=sid, agent_id=body.agent_id, harness=body.harness)
    if body.session_metadata:
        row = await session.get(AgentSession, sid)
        if row:
            row.session_metadata = body.session_metadata
    await session.commit()
    detail = await memory.get_session_detail(sid)
    return SessionSummary(**detail)


@router.get("/sessions", response_model=list[SessionSummary])
async def list_sessions(
    agent_id: UUID | None = None,
    limit: int = 50,
    session: AsyncSession = Depends(get_db_session),
) -> list[SessionSummary]:
    memory = MemoryService(session)
    rows = await memory.list_sessions(agent_id=agent_id, limit=limit)
    return [SessionSummary(**r) for r in rows]


@router.get("/sessions/{session_id}", response_model=SessionSummary)
async def fetch_session(
    session_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> SessionSummary:
    memory = MemoryService(session)
    detail = await memory.get_session_detail(session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return SessionSummary(**detail)


@router.get("/sessions/{session_id}/memory-risk")
async def session_memory_risk(
    session_id: str,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    memory = MemoryService(session)
    detail = await memory.get_session_detail(session_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Session not found")
    risk = detail.get("memory_risk_score") or 0.0
    turns = detail.get("turn_count") or 0
    level = "low" if risk < 0.3 else ("medium" if risk < 0.6 else "high")
    misuse_risk = min(1.0, turns * 0.02 + risk)
    return {
        "session_id": session_id,
        "memory_risk_score": risk,
        "turn_count": turns,
        "risk_level": level,
        "misuse_risk": round(misuse_risk, 3),
        "context_ref_count": detail.get("context_ref_count", 0),
        "recommendation": "monitor" if misuse_risk > 0.5 else "ok",
    }


@router.post("/memory/context/register", response_model=RegisterContextResponse)
async def register_context(
    body: RegisterContextRequest,
    session: AsyncSession = Depends(get_db_session),
) -> RegisterContextResponse:
    if not body.content and not body.content_hash:
        raise HTTPException(status_code=400, detail="content or content_hash required")
    await _ensure_agent(session, body.agent_id)
    memory = MemoryService(session)
    ref = await memory.register_context(
        agent_id=body.agent_id,
        session_id=body.session_id,
        content=body.content,
        content_hash=body.content_hash,
        trace_id=body.trace_id,
        turn_index=body.turn_index,
        token_estimate=body.token_estimate,
        pii_labels=body.pii_labels,
        sensitivity=body.sensitivity,
        harness=body.harness,
    )
    sess = await session.get(AgentSession, body.session_id)
    await session.commit()
    return RegisterContextResponse(
        ref_id=ref.id,
        content_hash=ref.content_hash,
        session_id=body.session_id,
        expires_at=ref.expires_at,
        memory_risk_score=sess.memory_risk_score if sess else None,
    )


@router.post("/memory/retrieve/evaluate", response_model=EvaluateRetrievalResponse)
async def check_retrieval(
    body: EvaluateRetrievalRequest,
    session: AsyncSession = Depends(get_db_session),
) -> EvaluateRetrievalResponse:
    memory = MemoryService(session)
    result = await memory.evaluate_retrieval(
        agent_id=body.agent_id,
        query=body.query,
        candidates=[c.model_dump() for c in body.candidates],
    )
    await session.commit()
    return EvaluateRetrievalResponse(**result)


@router.post("/memory/writes/request", response_model=MemoryWriteResponse)
async def request_memory_write(
    body: MemoryWriteRequestBody,
    session: AsyncSession = Depends(get_db_session),
    policy_engine: PolicyEngine = Depends(get_policy_engine),
    approvals: ApprovalService = Depends(get_approval_service),
) -> MemoryWriteResponse:
    await _ensure_agent(session, body.agent_id)
    memory = MemoryService(session)

    claim = body.payload.get("claim", "")
    pii_labels = body.payload.get("pii_labels") or []
    verification = body.payload.get("verification", "unverified")
    trust_score = float(body.payload.get("trust_score") or 0.5)

    attributes = {
        "action": f"memory.{body.write_type}",
        "write_type": body.write_type,
        "verification": verification,
        "pii_labels": pii_labels,
        "trust_score": trust_score,
        "agent_id": str(body.agent_id),
    }
    evaluation = policy_engine.evaluate(attributes)

    write_req = await memory.request_write(
        agent_id=body.agent_id,
        write_type=body.write_type,
        payload=body.payload,
        context_ref_id=body.context_ref_id,
        policy_decision=evaluation.decision.value,
        risk_score=evaluation.risk_score,
    )

    assertion_id = None
    approval_id = None
    message = evaluation.reason

    if evaluation.decision == Decision.BLOCK:
        message = f"Memory write blocked: {evaluation.reason}"
    elif evaluation.decision == Decision.REQUIRE_APPROVAL:
        gate_action = Action(
            agent_id=body.agent_id,
            type=f"memory.{body.write_type}",
            payload={
                "write_request_id": str(write_req.id),
                "claim": claim,
                **body.payload,
            },
            session_id=body.session_id,
            reasoning=body.payload.get("reasoning"),
            risk_score=evaluation.risk_score,
            decision=evaluation.decision.value,
        )
        session.add(gate_action)
        await session.flush()

        approval = await approvals.create_request(
            action_id=gate_action.id,
            approvers=evaluation.approvers,
            timeout=evaluation.timeout or "30m",
            on_timeout=evaluation.on_timeout,
        )
        approval_id = approval.id
        write_req.approval_id = approval_id
        message = (
            f"Memory write pending approval {approval_id}. "
            f"Approvers: {', '.join(evaluation.approvers) or 'security'}"
        )
    elif body.write_type == "assertion" and claim:
        assertion = await memory.create_assertion(
            agent_id=body.agent_id,
            claim=claim,
            domain=body.payload.get("domain"),
            confidence=float(body.payload.get("confidence") or 0.5),
            provenance=body.payload.get("provenance") or {},
            verification=verification,
            policy_decision=evaluation.decision.value,
            write_request_id=write_req.id,
        )
        assertion_id = assertion.id
        message = f"Assertion created with trust_score={assertion.trust_score}"

    await session.commit()
    return MemoryWriteResponse(
        write_id=write_req.id,
        decision=evaluation.decision.value,
        risk_score=evaluation.risk_score,
        assertion_id=assertion_id,
        approval_id=approval_id,
        message=message,
    )


@router.get("/memory/assertions", response_model=list[AssertionSummary])
async def list_assertions(
    agent_id: UUID | None = None,
    domain: str | None = None,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
) -> list[AssertionSummary]:
    memory = MemoryService(session)
    rows = await memory.list_assertions(agent_id=agent_id, domain=domain, limit=limit)
    return [
        AssertionSummary(
            id=r.id,
            agent_id=r.agent_id,
            domain=r.domain,
            claim=r.claim,
            claim_hash=r.claim_hash,
            confidence=r.confidence,
            trust_score=r.trust_score,
            decay_class=r.decay_class,
            verification=r.verification,
            verified_by=r.verified_by or [],
            policy_decision=r.policy_decision,
            created_at=r.created_at,
            last_verified_at=r.last_verified_at,
        )
        for r in rows
    ]


@router.post("/memory/assertions/{assertion_id}/verify", response_model=AssertionSummary)
async def verify_assertion(
    assertion_id: UUID,
    body: VerifyAssertionRequest,
    session: AsyncSession = Depends(get_db_session),
) -> AssertionSummary:
    memory = MemoryService(session)
    try:
        assertion = await memory.verify_assertion(
            assertion_id,
            verifier=body.verifier,
            approved=body.approved,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await session.commit()
    return AssertionSummary(
        id=assertion.id,
        agent_id=assertion.agent_id,
        domain=assertion.domain,
        claim=assertion.claim,
        claim_hash=assertion.claim_hash,
        confidence=assertion.confidence,
        trust_score=assertion.trust_score,
        decay_class=assertion.decay_class,
        verification=assertion.verification,
        verified_by=assertion.verified_by or [],
        policy_decision=assertion.policy_decision,
        created_at=assertion.created_at,
        last_verified_at=assertion.last_verified_at,
    )


@router.get("/sessions/{session_id}/context-refs")
async def list_session_context_refs(
    session_id: str,
    limit: int = 100,
    session: AsyncSession = Depends(get_db_session),
) -> list[dict]:
    memory = MemoryService(session)
    refs = await memory.list_context_refs(session_id=session_id, limit=limit)
    return [
        {
            "id": str(r.id),
            "content_hash": r.content_hash,
            "turn_index": r.turn_index,
            "pii_labels": r.pii_labels or [],
            "sensitivity": r.sensitivity,
            "token_estimate": r.token_estimate,
            "expires_at": r.expires_at.isoformat() if r.expires_at else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in refs
    ]


@router.post("/memory/assertions/consolidate")
async def consolidate_assertions(
    agent_id: UUID,
    domain: str | None = None,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    memory = MemoryService(session)
    result = await memory.consolidate_duplicates(agent_id=agent_id, domain=domain)
    await session.commit()
    return result

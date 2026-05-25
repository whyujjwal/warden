"""Memory governance service — TrustAgent-aligned oversight layer.

Warden stores refs, hashes, and governed assertions — not raw agent transcripts.
"""

import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import (
    ActionMemoryRef,
    AgentSession,
    MemoryAssertion,
    MemoryContextRef,
    MemoryWriteRequest,
)
from warden.ledger.service import AuditLedger

WORKING_MEMORY_TTL_HOURS = 24
PII_RISK_BUMP = 0.25
LOW_TRUST_THRESHOLD = 0.4


def hash_content(content: str | bytes) -> str:
    if isinstance(content, str):
        content = content.encode("utf-8")
    return hashlib.sha256(content).hexdigest()


def hash_claim(claim: str) -> str:
    normalized = " ".join(claim.strip().lower().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def compute_trust_score(
    *,
    confidence: float,
    verification: str,
    pii_labels: list[str] | None = None,
    decay_class: str = "normal",
) -> float:
    score = confidence
    if verification == "cross":
        score += 0.2
    elif verification == "single":
        score += 0.1
    elif verification == "disputed":
        score -= 0.3

    if pii_labels:
        score -= min(0.3, len(pii_labels) * 0.1)

    if decay_class == "volatile":
        score -= 0.1
    elif decay_class == "stable":
        score += 0.05

    return round(max(0.0, min(1.0, score)), 3)


class MemoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def ensure_session(
        self,
        *,
        session_id: str,
        agent_id: UUID,
        harness: str | None = None,
    ) -> AgentSession:
        existing = await self.session.get(AgentSession, session_id)
        if existing:
            return existing
        row = AgentSession(id=session_id, agent_id=agent_id, harness=harness)
        self.session.add(row)
        await self.session.flush()
        return row

    async def register_context(
        self,
        *,
        agent_id: UUID,
        session_id: str,
        content: str | None = None,
        content_hash: str | None = None,
        trace_id: str | None = None,
        turn_index: int | None = None,
        token_estimate: int | None = None,
        pii_labels: list[str] | None = None,
        sensitivity: str | None = None,
        harness: str | None = None,
    ) -> MemoryContextRef:
        await self.ensure_session(session_id=session_id, agent_id=agent_id, harness=harness)

        digest = content_hash or hash_content(content or "")
        expires = datetime.now(UTC) + timedelta(hours=WORKING_MEMORY_TTL_HOURS)

        ref = MemoryContextRef(
            agent_id=agent_id,
            session_id=session_id,
            trace_id=trace_id,
            content_hash=digest,
            turn_index=turn_index,
            token_estimate=token_estimate,
            pii_labels=pii_labels or [],
            sensitivity=sensitivity,
            expires_at=expires,
        )
        self.session.add(ref)

        sess = await self.session.get(AgentSession, session_id)
        if sess:
            if turn_index is not None:
                sess.turn_count = max(sess.turn_count, turn_index)
            risk = 0.1
            if pii_labels:
                risk += PII_RISK_BUMP * len(pii_labels)
            if sensitivity in ("confidential", "restricted"):
                risk += 0.2
            sess.memory_risk_score = round(min(1.0, risk), 3)

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.context_registered",
            actor=str(agent_id),
            payload={
                "ref_id": str(ref.id),
                "session_id": session_id,
                "content_hash": digest,
                "pii_labels": pii_labels or [],
                "turn_index": turn_index,
            },
        )
        await self.session.flush()
        return ref

    async def evaluate_retrieval(
        self,
        *,
        agent_id: UUID,
        query: str,
        candidates: list[dict],
    ) -> dict:
        """TrustRAG-style pre-check on retrieval candidates before use."""
        results = []
        blocked = 0
        approval_needed = 0
        aggregate_risk = 0.0

        for idx, cand in enumerate(candidates):
            trust = float(cand.get("trust_score") or 0.5)
            pii = cand.get("pii_labels") or []
            sensitivity = cand.get("sensitivity")

            risk = 1.0 - trust
            if pii:
                risk += PII_RISK_BUMP * len(pii)
            if sensitivity in ("confidential", "restricted"):
                risk += 0.15
            risk = round(min(1.0, risk), 3)
            aggregate_risk += risk

            if trust < LOW_TRUST_THRESHOLD:
                decision = "block"
                blocked += 1
            elif pii and trust < 0.6:
                decision = "require_approval"
                approval_needed += 1
            else:
                decision = "allow"

            results.append(
                {
                    "index": idx,
                    "external_uri": cand.get("external_uri"),
                    "ref_id": cand.get("ref_id"),
                    "trust_score": trust,
                    "risk_score": risk,
                    "decision": decision,
                    "reason": f"trust={trust}, pii={len(pii)}, sensitivity={sensitivity}",
                }
            )

        result = {
            "query_hash": hash_content(query),
            "candidates": results,
            "aggregate_risk": round(aggregate_risk, 3),
            "blocked_count": blocked,
            "approval_required_count": approval_needed,
            "recommendation": "block" if blocked else ("review" if approval_needed else "allow"),
        }

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.retrieval_evaluated",
            actor=str(agent_id),
            payload={
                "query_hash": result["query_hash"],
                "recommendation": result["recommendation"],
                "blocked_count": blocked,
                "candidate_count": len(candidates),
            },
        )
        return result

    async def request_write(
        self,
        *,
        agent_id: UUID,
        write_type: str,
        payload: dict,
        context_ref_id: UUID | None = None,
        policy_decision: str = "allow",
        risk_score: float = 0.0,
    ) -> MemoryWriteRequest:
        req = MemoryWriteRequest(
            agent_id=agent_id,
            write_type=write_type,
            payload=payload,
            context_ref_id=context_ref_id,
            decision=policy_decision,
            risk_score=risk_score,
        )
        self.session.add(req)

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.write_requested",
            actor=str(agent_id),
            payload={
                "write_id": str(req.id),
                "write_type": write_type,
                "decision": policy_decision,
                "risk_score": risk_score,
            },
        )
        await self.session.flush()
        return req

    async def create_assertion(
        self,
        *,
        agent_id: UUID,
        claim: str,
        domain: str | None = None,
        confidence: float = 0.5,
        provenance: dict | None = None,
        verification: str = "unverified",
        policy_decision: str = "allow",
        write_request_id: UUID | None = None,
    ) -> MemoryAssertion:
        claim_h = hash_claim(claim)
        trust = compute_trust_score(confidence=confidence, verification=verification)

        assertion = MemoryAssertion(
            agent_id=agent_id,
            domain=domain,
            claim=claim,
            claim_hash=claim_h,
            confidence=confidence,
            trust_score=trust,
            provenance=provenance or {},
            verification=verification,
            policy_decision=policy_decision,
        )
        self.session.add(assertion)
        await self.session.flush()

        if write_request_id:
            wr = await self.session.get(MemoryWriteRequest, write_request_id)
            if wr:
                wr.assertion_id = assertion.id

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.assertion_created",
            actor=str(agent_id),
            payload={
                "assertion_id": str(assertion.id),
                "claim_hash": claim_h,
                "trust_score": trust,
                "domain": domain,
            },
        )
        return assertion

    async def verify_assertion(
        self,
        assertion_id: UUID,
        *,
        verifier: str,
        approved: bool = True,
    ) -> MemoryAssertion:
        assertion = await self.session.get(MemoryAssertion, assertion_id)
        if assertion is None:
            raise ValueError(f"Assertion {assertion_id} not found")

        verified_by = list(assertion.verified_by or [])
        if verifier not in verified_by:
            verified_by.append(verifier)
        assertion.verified_by = verified_by
        assertion.last_verified_at = datetime.now(UTC)

        if approved:
            assertion.verification = "cross" if len(verified_by) >= 2 else "single"
        else:
            assertion.verification = "disputed"

        assertion.trust_score = compute_trust_score(
            confidence=assertion.confidence,
            verification=assertion.verification,
            decay_class=assertion.decay_class,
        )

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.assertion_verified",
            actor=verifier,
            payload={
                "assertion_id": str(assertion_id),
                "verification": assertion.verification,
                "trust_score": assertion.trust_score,
            },
        )
        return assertion

    async def link_memory_to_action(
        self,
        *,
        action_id: UUID,
        refs: list[dict],
    ) -> list[ActionMemoryRef]:
        linked = []
        for ref in refs:
            ref_id_raw = ref.get("ref_id")
            if ref_id_raw is not None and not isinstance(ref_id_raw, UUID):
                ref_id_raw = UUID(str(ref_id_raw))
            row = ActionMemoryRef(
                action_id=action_id,
                ref_type=ref.get("ref_type", "external"),
                ref_id=ref_id_raw,
                external_uri=ref.get("external_uri"),
                retrieval_score=ref.get("retrieval_score"),
                trust_score_at_use=ref.get("trust_score"),
            )
            self.session.add(row)
            linked.append(row)
        await self.session.flush()
        return linked

    async def get_session_detail(self, session_id: str) -> dict | None:
        sess = await self.session.get(AgentSession, session_id)
        if sess is None:
            return None

        ctx_count = await self.session.scalar(
            select(func.count())
            .select_from(MemoryContextRef)
            .where(MemoryContextRef.session_id == session_id)
        )
        assertion_count = await self.session.scalar(
            select(func.count())
            .select_from(MemoryAssertion)
            .where(MemoryAssertion.agent_id == sess.agent_id)
        )

        return {
            "id": sess.id,
            "agent_id": str(sess.agent_id),
            "harness": sess.harness,
            "status": sess.status,
            "memory_risk_score": sess.memory_risk_score,
            "turn_count": sess.turn_count,
            "session_metadata": sess.session_metadata,
            "started_at": sess.started_at.isoformat() if sess.started_at else None,
            "ended_at": sess.ended_at.isoformat() if sess.ended_at else None,
            "context_ref_count": ctx_count or 0,
            "assertion_count": assertion_count or 0,
        }

    async def list_sessions(
        self,
        *,
        agent_id: UUID | None = None,
        limit: int = 50,
    ) -> list[dict]:
        query = select(AgentSession).order_by(AgentSession.started_at.desc()).limit(limit)
        if agent_id:
            query = query.where(AgentSession.agent_id == agent_id)
        result = await self.session.execute(query)
        rows = []
        for sess in result.scalars().all():
            detail = await self.get_session_detail(sess.id)
            if detail:
                rows.append(detail)
        return rows

    async def list_assertions(
        self,
        *,
        agent_id: UUID | None = None,
        domain: str | None = None,
        limit: int = 100,
    ) -> list[MemoryAssertion]:
        query = (
            select(MemoryAssertion)
            .where(MemoryAssertion.superseded_by.is_(None))
            .order_by(MemoryAssertion.created_at.desc())
            .limit(limit)
        )
        if agent_id:
            query = query.where(MemoryAssertion.agent_id == agent_id)
        if domain:
            query = query.where(MemoryAssertion.domain == domain)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def list_context_refs(
        self,
        *,
        session_id: str,
        limit: int = 100,
    ) -> list[MemoryContextRef]:
        query = (
            select(MemoryContextRef)
            .where(MemoryContextRef.session_id == session_id)
            .order_by(MemoryContextRef.turn_index.asc().nulls_last(), MemoryContextRef.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def finalize_approved_write(
        self,
        *,
        write_request_id: UUID,
        edited_payload: dict | None = None,
    ) -> MemoryAssertion | None:
        """Create assertion after human approval of a memory write."""
        wr = await self.session.get(MemoryWriteRequest, write_request_id)
        if wr is None:
            return None
        if wr.assertion_id:
            return await self.session.get(MemoryAssertion, wr.assertion_id)

        payload = dict(wr.payload)
        if edited_payload:
            payload.update(edited_payload)

        claim = payload.get("claim", "")
        if not claim:
            return None

        assertion = await self.create_assertion(
            agent_id=wr.agent_id,
            claim=claim,
            domain=payload.get("domain"),
            confidence=float(payload.get("confidence") or 0.5),
            provenance={**(payload.get("provenance") or {}), "approved_via": str(wr.approval_id)},
            verification=payload.get("verification", "single"),
            policy_decision="allow",
            write_request_id=wr.id,
        )
        wr.decision = "allow"
        return assertion

    async def supersede_assertion(
        self,
        assertion_id: UUID,
        *,
        superseded_by: UUID,
        reason: str = "consolidation",
    ) -> MemoryAssertion:
        assertion = await self.session.get(MemoryAssertion, assertion_id)
        if assertion is None:
            raise ValueError(f"Assertion {assertion_id} not found")
        assertion.superseded_by = superseded_by

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="memory.assertion_superseded",
            actor="memory_service",
            payload={
                "assertion_id": str(assertion_id),
                "superseded_by": str(superseded_by),
                "reason": reason,
            },
        )
        return assertion

    async def consolidate_duplicates(
        self,
        *,
        agent_id: UUID,
        domain: str | None = None,
    ) -> dict:
        """Merge duplicate claim_hash assertions — keep highest trust, supersede rest."""
        query = (
            select(MemoryAssertion)
            .where(MemoryAssertion.agent_id == agent_id, MemoryAssertion.superseded_by.is_(None))
            .order_by(MemoryAssertion.claim_hash, MemoryAssertion.trust_score.desc())
        )
        if domain:
            query = query.where(MemoryAssertion.domain == domain)
        result = await self.session.execute(query)
        rows = list(result.scalars().all())

        by_hash: dict[str, list[MemoryAssertion]] = {}
        for row in rows:
            by_hash.setdefault(row.claim_hash, []).append(row)

        merged = 0
        kept = 0
        for claim_hash, group in by_hash.items():
            if len(group) <= 1:
                kept += 1
                continue
            winner = group[0]
            kept += 1
            for loser in group[1:]:
                await self.supersede_assertion(loser.id, superseded_by=winner.id)
                merged += 1

        return {"duplicates_merged": merged, "unique_claims": kept, "agent_id": str(agent_id)}

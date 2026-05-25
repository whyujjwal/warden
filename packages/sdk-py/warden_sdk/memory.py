"""Memory governance helpers — TrustAgent-aligned oversight for agent memory.

Standalone async functions accept an optional ``httpx.AsyncClient`` (for
``WardenAgent`` reuse) or create a short-lived client against ``WARDEN_API_URL``.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

import httpx


def _default_api() -> str:
    return os.environ.get("WARDEN_API_URL", "http://localhost:8001")


def hash_content(content: str | bytes) -> str:
    """SHA-256 digest of working-memory content (matches Warden core)."""
    if isinstance(content, str):
        content = content.encode("utf-8")
    return hashlib.sha256(content).hexdigest()


@dataclass
class MemoryRef:
    ref_type: str = "external"
    ref_id: UUID | None = None
    external_uri: str | None = None
    retrieval_score: float | None = None
    trust_score: float | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"ref_type": self.ref_type}
        if self.ref_id is not None:
            data["ref_id"] = str(self.ref_id)
        if self.external_uri is not None:
            data["external_uri"] = self.external_uri
        if self.retrieval_score is not None:
            data["retrieval_score"] = self.retrieval_score
        if self.trust_score is not None:
            data["trust_score"] = self.trust_score
        return data


@dataclass
class ContextRegistration:
    ref_id: UUID
    content_hash: str
    session_id: str
    expires_at: datetime | None = None
    memory_risk_score: float | None = None


@dataclass
class RetrievalEvaluation:
    query_hash: str
    candidates: list[dict[str, Any]]
    aggregate_risk: float
    blocked_count: int
    approval_required_count: int
    recommendation: str


@dataclass
class AssertionProposal:
    write_id: UUID
    decision: str
    risk_score: float
    assertion_id: UUID | None = None
    approval_id: UUID | None = None
    message: str = ""


async def _post(
    path: str,
    body: dict[str, Any],
    *,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    if client is not None:
        resp = await client.post(path, json=body)
        resp.raise_for_status()
        return resp.json()

    base = api_url or _default_api()
    async with httpx.AsyncClient(base_url=base, timeout=30.0) as ephemeral:
        resp = await ephemeral.post(path, json=body)
        resp.raise_for_status()
        return resp.json()


async def register_context(
    *,
    agent_id: UUID,
    session_id: str,
    content: str | None = None,
    content_hash: str | None = None,
    turn_index: int | None = None,
    pii_labels: list[str] | None = None,
    sensitivity: str | None = None,
    trace_id: str | None = None,
    token_estimate: int | None = None,
    harness: str | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> ContextRegistration:
    """Register a working-memory snapshot (hash + labels, no raw transcript)."""
    body: dict[str, Any] = {
        "agent_id": str(agent_id),
        "session_id": session_id,
        "turn_index": turn_index,
        "pii_labels": pii_labels or [],
        "sensitivity": sensitivity,
        "trace_id": trace_id,
        "token_estimate": token_estimate,
        "harness": harness,
    }
    if content is not None:
        body["content"] = content
    if content_hash is not None:
        body["content_hash"] = content_hash

    data = await _post("/v1/memory/context/register", body, api_url=api_url, client=client)
    expires = data.get("expires_at")
    return ContextRegistration(
        ref_id=UUID(data["ref_id"]),
        content_hash=data["content_hash"],
        session_id=data["session_id"],
        expires_at=datetime.fromisoformat(expires) if expires else None,
        memory_risk_score=data.get("memory_risk_score"),
    )


async def check_retrieval(
    *,
    agent_id: UUID,
    query: str,
    candidates: list[dict[str, Any]] | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> RetrievalEvaluation:
    """Pre-check retrieval candidates before using them in an action."""
    data = await _post(
        "/v1/memory/retrieve/evaluate",
        {
            "agent_id": str(agent_id),
            "query": query,
            "candidates": candidates or [],
        },
        api_url=api_url,
        client=client,
    )
    return RetrievalEvaluation(
        query_hash=data["query_hash"],
        candidates=data.get("candidates") or [],
        aggregate_risk=float(data.get("aggregate_risk") or 0.0),
        blocked_count=int(data.get("blocked_count") or 0),
        approval_required_count=int(data.get("approval_required_count") or 0),
        recommendation=data.get("recommendation") or "ok",
    )


async def propose_assertion(
    *,
    agent_id: UUID,
    claim: str,
    domain: str | None = None,
    confidence: float = 0.5,
    session_id: str | None = None,
    context_ref_id: UUID | None = None,
    verification: str = "unverified",
    pii_labels: list[str] | None = None,
    provenance: dict[str, Any] | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> AssertionProposal:
    """Request a governed semantic-memory write (assertion) through policy."""
    payload: dict[str, Any] = {
        "claim": claim,
        "domain": domain,
        "confidence": confidence,
        "verification": verification,
        "pii_labels": pii_labels or [],
        "provenance": provenance or {},
    }
    body: dict[str, Any] = {
        "agent_id": str(agent_id),
        "write_type": "assertion",
        "payload": payload,
    }
    if session_id is not None:
        body["session_id"] = session_id
    if context_ref_id is not None:
        body["context_ref_id"] = str(context_ref_id)

    data = await _post("/v1/memory/writes/request", body, api_url=api_url, client=client)
    assertion_id = data.get("assertion_id")
    approval_id = data.get("approval_id")
    return AssertionProposal(
        write_id=UUID(data["write_id"]),
        decision=data["decision"],
        risk_score=float(data.get("risk_score") or 0.0),
        assertion_id=UUID(assertion_id) if assertion_id else None,
        approval_id=UUID(approval_id) if approval_id else None,
        message=data.get("message") or "",
    )

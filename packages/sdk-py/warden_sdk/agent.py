"""WardenAgent — session-scoped client for AI agents and harnesses.

Bundles agent_id + session_id + base_url, threads trace_ids through related
actions, and exposes high-level helpers for the most common control-flow:

    async with WardenAgent("billing-bot") as agent:
        result = await agent.guarded(
            "payment.send",
            payload={"amount": 5000, "to": "vendor"},
            reasoning="Pay invoice INV-42",
            wait=True,
        )

Designed for harnesses that need pause/resume: the SDK can either block until
the human decides (`wait=True`), or register a webhook callback and return a
`Pending` so the harness parks the run.
"""

from __future__ import annotations

import asyncio
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any, AsyncIterator
from uuid import UUID, uuid4

import httpx

from warden_sdk.memory import (
    AssertionProposal,
    ContextRegistration,
    MemoryRef,
    RetrievalEvaluation,
    check_retrieval as _check_retrieval,
    propose_assertion as _propose_assertion,
    register_context as _register_context,
)
from warden_sdk.task import TaskRun, trigger as _trigger_task


def _default_api() -> str:
    return os.environ.get("WARDEN_API_URL", "http://localhost:8001")


class WardenError(Exception):
    pass


class WardenBlocked(WardenError):
    pass


class WardenDenied(WardenError):
    pass


class WardenExpired(WardenError):
    pass


class WardenRateLimited(WardenError):
    def __init__(self, retry_after: float, detail: dict):
        self.retry_after = retry_after
        self.detail = detail
        super().__init__(f"Rate limited, retry in {retry_after:.1f}s")


@dataclass
class Pending:
    action_id: UUID
    approval_id: UUID
    risk_score: float
    risk_tier: str
    trace_id: str
    message: str


@dataclass
class Allowed:
    action_id: UUID
    risk_score: float
    risk_tier: str
    trace_id: str
    idempotent_replay: bool = False


@dataclass
class WardenAgent:
    name: str
    agent_id: UUID = field(default_factory=uuid4)
    session_id: str = field(default_factory=lambda: str(uuid4()))
    api_url: str = field(default_factory=_default_api)
    default_callback_url: str | None = None
    default_callback_secret: str | None = None

    _client: httpx.AsyncClient | None = None
    _current_trace: str | None = None

    async def __aenter__(self) -> "WardenAgent":
        self._client = httpx.AsyncClient(base_url=self.api_url, timeout=30.0)
        return self

    async def __aexit__(self, *exc: Any) -> None:
        if self._client:
            await self._client.aclose()
        self._client = None

    def _ensure(self) -> httpx.AsyncClient:
        if self._client is None:
            raise RuntimeError("Use WardenAgent inside `async with` block")
        return self._client

    @asynccontextmanager
    async def trace(self, *, parent: str | None = None) -> AsyncIterator[str]:
        """Group related actions under a single trace_id."""
        previous = self._current_trace
        trace_id = str(uuid4())
        self._current_trace = trace_id
        try:
            yield trace_id
        finally:
            self._current_trace = previous

    async def request(
        self,
        action_type: str,
        *,
        payload: dict[str, Any] | None = None,
        reasoning: str | None = None,
        idempotency_key: str | None = None,
        callback_url: str | None = None,
        callback_secret: str | None = None,
        data_sensitivity: str | None = None,
        parent_trace_id: str | None = None,
        memory_refs: list[MemoryRef] | None = None,
    ) -> Allowed | Pending:
        """Request a single action. Raises on BLOCK/DENY, returns object otherwise."""
        client = self._ensure()
        body = {
            "agent_id": str(self.agent_id),
            "session_id": self.session_id,
            "type": action_type,
            "payload": payload or {},
            "reasoning": reasoning,
            "idempotency_key": idempotency_key,
            "trace_id": self._current_trace,
            "parent_trace_id": parent_trace_id,
            "data_sensitivity": data_sensitivity,
            "callback_url": callback_url or self.default_callback_url,
            "callback_secret": callback_secret or self.default_callback_secret,
        }
        if memory_refs:
            body["memory_refs"] = [r.to_dict() for r in memory_refs]
        headers = {}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        resp = await client.post("/v1/actions/request", json=body, headers=headers)
        if resp.status_code == 429:
            data = resp.json().get("detail", {})
            raise WardenRateLimited(float(data.get("retry_after", 1.0)), data)
        resp.raise_for_status()
        data = resp.json()

        decision = data["decision"]
        action_id = UUID(data["action_id"])
        trace_id = data.get("trace_id") or self._current_trace or ""
        risk_score = float(data.get("risk_score") or 0.0)
        risk_tier = data.get("risk_tier") or "low"

        if decision == "block":
            raise WardenBlocked(data.get("message") or "Blocked by policy")
        if decision == "require_approval":
            return Pending(
                action_id=action_id,
                approval_id=UUID(data["approval_id"]),
                risk_score=risk_score,
                risk_tier=risk_tier,
                trace_id=trace_id,
                message=data.get("message", ""),
            )
        return Allowed(
            action_id=action_id,
            risk_score=risk_score,
            risk_tier=risk_tier,
            trace_id=trace_id,
            idempotent_replay=bool(data.get("idempotent_replay")),
        )

    async def wait_for(
        self,
        approval_id: UUID,
        *,
        timeout: float = 900.0,
        poll_interval: float = 2.0,
    ) -> dict:
        client = self._ensure()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            resp = await client.get(f"/v1/approvals/{approval_id}")
            resp.raise_for_status()
            data = resp.json()
            status = data["status"]
            if status in {"approved", "edited"}:
                return data
            if status == "denied":
                raise WardenDenied(f"Approval {approval_id} denied")
            if status == "expired":
                raise WardenExpired(f"Approval {approval_id} expired")
            await asyncio.sleep(poll_interval)
        raise WardenError(f"Approval {approval_id} undecided within {timeout}s")

    async def guarded(
        self,
        action_type: str,
        *,
        payload: dict[str, Any] | None = None,
        wait: bool = False,
        **kwargs: Any,
    ) -> Allowed:
        """Convenience: request → (optionally) wait → return Allowed."""
        result = await self.request(action_type, payload=payload, **kwargs)
        if isinstance(result, Allowed):
            return result
        if not wait:
            raise WardenError(f"Approval pending ({result.approval_id}); use wait=True or poll")
        await self.wait_for(result.approval_id)
        return Allowed(
            action_id=result.action_id,
            risk_score=result.risk_score,
            risk_tier=result.risk_tier,
            trace_id=result.trace_id,
        )

    async def report(
        self,
        action_id: UUID,
        *,
        success: bool = True,
        result: dict | None = None,
        error: str | None = None,
        latency_ms: int | None = None,
    ) -> None:
        client = self._ensure()
        resp = await client.post(
            f"/v1/actions/{action_id}/outcome",
            json={
                "success": success,
                "result": result or {},
                "error": error,
                "latency_ms": latency_ms,
            },
        )
        resp.raise_for_status()

    async def register_context(
        self,
        content: str,
        *,
        turn_index: int | None = None,
        pii_labels: list[str] | None = None,
        sensitivity: str | None = None,
        token_estimate: int | None = None,
    ) -> ContextRegistration:
        """Register a working-memory snapshot for this session."""
        return await _register_context(
            agent_id=self.agent_id,
            session_id=self.session_id,
            content=content,
            turn_index=turn_index,
            pii_labels=pii_labels,
            sensitivity=sensitivity,
            trace_id=self._current_trace,
            token_estimate=token_estimate,
            client=self._ensure(),
        )

    async def check_retrieval(
        self,
        query: str,
        candidates: list[dict[str, Any]] | None = None,
    ) -> RetrievalEvaluation:
        """Pre-check retrieval candidates before using them in an action."""
        return await _check_retrieval(
            agent_id=self.agent_id,
            query=query,
            candidates=candidates,
            client=self._ensure(),
        )

    async def propose_assertion(
        self,
        claim: str,
        *,
        domain: str | None = None,
        confidence: float = 0.5,
        context_ref_id: UUID | None = None,
        verification: str = "unverified",
        pii_labels: list[str] | None = None,
    ) -> AssertionProposal:
        """Request a governed semantic-memory write through policy."""
        return await _propose_assertion(
            agent_id=self.agent_id,
            claim=claim,
            domain=domain,
            confidence=confidence,
            session_id=self.session_id,
            context_ref_id=context_ref_id,
            verification=verification,
            pii_labels=pii_labels,
            client=self._ensure(),
        )

    async def trigger_task(
        self,
        task_id: str,
        payload: dict[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
        delay_seconds: int | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        priority: int = 0,
    ) -> TaskRun:
        """Enqueue an orchestrator task run scoped to this agent."""
        return await _trigger_task(
            task_id,
            payload=payload,
            agent_id=self.agent_id,
            idempotency_key=idempotency_key,
            delay_seconds=delay_seconds,
            tags=tags,
            metadata=metadata,
            priority=priority,
            client=self._ensure(),
        )

    async def batch_evaluate(self, actions: list[dict[str, Any]]) -> dict:
        client = self._ensure()
        formatted = [
            {
                "agent_id": str(self.agent_id),
                "type": a["type"],
                "payload": a.get("payload", {}),
                "reasoning": a.get("reasoning"),
            }
            for a in actions
        ]
        resp = await client.post(
            "/v1/actions/batch-evaluate",
            json={"actions": formatted, "halt_on_block": True},
        )
        resp.raise_for_status()
        return resp.json()

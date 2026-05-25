from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class MemoryRefSchema(BaseModel):
    ref_type: str = "external"
    ref_id: UUID | None = None
    external_uri: str | None = None
    retrieval_score: float | None = None
    trust_score: float | None = None


class SessionCreateRequest(BaseModel):
    agent_id: UUID
    session_id: str | None = None
    harness: str | None = None
    session_metadata: dict[str, Any] = Field(default_factory=dict)


class SessionSummary(BaseModel):
    id: str
    agent_id: str
    harness: str | None = None
    status: str
    memory_risk_score: float | None = None
    turn_count: int = 0
    session_metadata: dict[str, Any] = Field(default_factory=dict)
    started_at: str | None = None
    ended_at: str | None = None
    context_ref_count: int = 0
    assertion_count: int = 0


class RegisterContextRequest(BaseModel):
    agent_id: UUID
    session_id: str
    content: str | None = None
    content_hash: str | None = None
    trace_id: str | None = None
    turn_index: int | None = None
    token_estimate: int | None = None
    pii_labels: list[str] = Field(default_factory=list)
    sensitivity: str | None = None
    harness: str | None = None


class RegisterContextResponse(BaseModel):
    ref_id: UUID
    content_hash: str
    session_id: str
    expires_at: datetime | None = None
    memory_risk_score: float | None = None


class RetrievalCandidate(BaseModel):
    external_uri: str | None = None
    ref_id: UUID | None = None
    trust_score: float = 0.5
    pii_labels: list[str] = Field(default_factory=list)
    sensitivity: str | None = None


class EvaluateRetrievalRequest(BaseModel):
    agent_id: UUID
    query: str
    candidates: list[RetrievalCandidate] = Field(default_factory=list)


class EvaluateRetrievalResponse(BaseModel):
    query_hash: str
    candidates: list[dict[str, Any]]
    aggregate_risk: float
    blocked_count: int
    approval_required_count: int
    recommendation: str


class MemoryWriteRequestBody(BaseModel):
    agent_id: UUID
    write_type: str = "assertion"
    payload: dict[str, Any] = Field(default_factory=dict)
    context_ref_id: UUID | None = None
    session_id: str | None = None


class MemoryWriteResponse(BaseModel):
    write_id: UUID
    decision: str
    risk_score: float
    assertion_id: UUID | None = None
    approval_id: UUID | None = None
    message: str


class AssertionSummary(BaseModel):
    id: UUID
    agent_id: UUID
    domain: str | None = None
    claim: str
    claim_hash: str
    confidence: float
    trust_score: float
    decay_class: str
    verification: str
    verified_by: list[str] = Field(default_factory=list)
    policy_decision: str | None = None
    created_at: datetime
    last_verified_at: datetime | None = None


class VerifyAssertionRequest(BaseModel):
    verifier: str
    approved: bool = True

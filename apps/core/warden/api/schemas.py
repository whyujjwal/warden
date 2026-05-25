from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from warden.db.models import ApprovalStatus
from warden.policy.engine import Decision


class HealthResponse(BaseModel):
    status: str
    version: str


from warden.api.memory_schemas import MemoryRefSchema


class ActionRequest(BaseModel):
    agent_id: UUID
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    target: str | None = None
    value: str | None = None
    data_sensitivity: str | None = None
    trace_id: str | None = None
    parent_trace_id: str | None = None
    session_id: str | None = None
    reasoning: str | None = None
    idempotency_key: str | None = None
    callback_url: str | None = None
    callback_secret: str | None = None
    memory_refs: list[MemoryRefSchema] = Field(default_factory=list)


class ActionResponse(BaseModel):
    action_id: UUID
    decision: Decision
    approval_id: UUID | None = None
    message: str
    risk_score: float | None = None
    risk_tier: str | None = None
    policy_version: int | None = None
    trace_id: str | None = None
    idempotent_replay: bool = False
    rate_limit_remaining: int | None = None


class BatchActionRequest(BaseModel):
    actions: list[ActionRequest]
    halt_on_block: bool = True


class BatchActionItem(BaseModel):
    index: int
    decision: Decision
    risk_score: float
    risk_tier: str
    reason: str
    approvers: list[str]


class BatchActionResponse(BaseModel):
    items: list[BatchActionItem]
    aggregate_risk: float
    blocked_count: int
    approval_required_count: int


class ActionOutcomeRequest(BaseModel):
    result: dict[str, Any] = Field(default_factory=dict)
    success: bool = True
    error: str | None = None
    latency_ms: int | None = None


class ActionOutcomeResponse(BaseModel):
    action_id: UUID
    recorded: bool


class AuditVerifyResponse(BaseModel):
    valid: bool
    event_count: int


class PolicyEvaluateRequest(BaseModel):
    attributes: dict[str, Any]


class PolicyEvaluateResponse(BaseModel):
    decision: Decision
    policy_version: int
    reason: str
    approvers: list[str]
    timeout: str | None = None
    on_timeout: str = "deny"
    risk_score: float = 0.0
    risk_tier: str = "low"


class PolicyRuleSchema(BaseModel):
    match: dict[str, str]
    when: dict[str, Any] = Field(default_factory=dict)
    decision: Decision
    approvers: list[str] = Field(default_factory=list)
    timeout: str | None = None
    on_timeout: str = "deny"
    risk_tier: str = "low"


class PolicyDocument(BaseModel):
    version: int
    rules: list[PolicyRuleSchema]


class AgentSummary(BaseModel):
    id: UUID
    name: str
    environment: str
    status: str
    identity_key: str
    scopes: list[Any]
    created_at: datetime
    action_count: int = 0
    rate_limit_count: int | None = None
    rate_limit_limit: int | None = None


class ActionSummary(BaseModel):
    id: UUID
    agent_id: UUID
    type: str
    payload: dict[str, Any]
    decision: str | None
    risk_score: float | None
    trace_id: str | None
    parent_trace_id: str | None
    session_id: str | None
    reasoning: str | None
    proposed_at: datetime


class TraceNode(BaseModel):
    trace_id: str
    agent_id: UUID
    actions: list[ActionSummary]
    started_at: datetime
    ended_at: datetime | None
    total_risk: float
    decisions: dict[str, int]


class AuditEventSummary(BaseModel):
    id: UUID
    seq: int
    action_id: UUID | None
    event_type: str
    actor: str | None
    policy_version: int | None
    payload_snapshot: dict[str, Any]
    prev_hash: str
    hash: str
    created_at: datetime


class DashboardStats(BaseModel):
    pending_approvals: int
    total_agents: int
    total_actions: int
    audit_events: int
    chain_valid: bool
    kill_switch_active: bool
    global_halt: bool
    quarantined_count: int
    avg_risk_score: float
    rate_limited_agents: int


class KillSwitchStatus(BaseModel):
    global_halt: bool
    quarantined_agents: list[str]
    active: bool


class RateLimitStatus(BaseModel):
    agent_id: UUID
    count: int
    limit: int
    window_seconds: int
    allowed: bool


class ApprovalSummary(BaseModel):
    id: UUID
    action_id: UUID
    status: ApprovalStatus
    assignee_role: str | None
    channel: str | None
    expires_at: datetime | None
    created_at: datetime
    action_type: str | None = None
    action_payload: dict[str, Any] | None = None
    risk_score: float | None = None
    reasoning: str | None = None
    callback_url: str | None = None
    callback_status: str | None = None


class ApprovalDetail(ApprovalSummary):
    decided_by: UUID | None = None
    decided_at: datetime | None = None
    edited_payload: dict[str, Any] | None = None


class ApprovalDecideRequest(BaseModel):
    approved: bool
    decided_by: UUID | None = None
    edited_payload: dict[str, Any] | None = None


class ApprovalDecideResponse(BaseModel):
    approval_id: UUID
    status: ApprovalStatus
    action_id: UUID
    message: str

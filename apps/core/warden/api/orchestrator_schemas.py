"""Pydantic schemas for orchestrator API."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class TaskStepSchema(BaseModel):
    name: str
    action_type: str | None = None
    type: str = "action"
    payload: dict[str, Any] = Field(default_factory=dict)
    timeout_seconds: int | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class TaskRegisterRequest(BaseModel):
    id: str
    name: str
    description: str = ""
    steps: list[dict[str, Any]] = Field(default_factory=list)
    retry_config: dict[str, Any] = Field(default_factory=lambda: {"max_attempts": 3})
    queue_config: dict[str, Any] = Field(
        default_factory=lambda: {"name": "default", "concurrency_limit": 10}
    )
    handler_type: str = "inline"
    webhook_url: str | None = None
    active: bool = True
    machine: str = "default"
    max_duration_seconds: int | None = None
    ttl_seconds: int | None = None


class TaskSummary(BaseModel):
    id: str
    name: str
    description: str
    steps: list[dict[str, Any]]
    retry_config: dict[str, Any]
    queue_config: dict[str, Any]
    handler_type: str
    webhook_url: str | None
    active: bool
    machine: str
    max_duration_seconds: int | None
    ttl_seconds: int | None
    created_at: datetime | None = None


class TriggerRunRequest(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    agent_id: UUID | None = None
    idempotency_key: str | None = None
    delay_seconds: int | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    priority: int = 0
    parent_run_id: UUID | None = None
    root_run_id: UUID | None = None


class BatchTriggerItem(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    agent_id: UUID | None = None
    idempotency_key: str | None = None
    delay_seconds: int | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    priority: int = 0
    parent_run_id: UUID | None = None
    root_run_id: UUID | None = None


class BatchTriggerRequest(BaseModel):
    items: list[BatchTriggerItem] = Field(default_factory=list)


class BatchTriggerResponse(BaseModel):
    runs: list["RunSummary"] = Field(default_factory=list)


class RunMetadataPatchRequest(BaseModel):
    metadata: dict[str, Any] = Field(default_factory=dict)
    merge: bool = True


class RunTagsRequest(BaseModel):
    tags: list[str] = Field(default_factory=list)


class WaitCreateRequest(BaseModel):
    timeout_seconds: int | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    step_id: UUID | None = None


class EventTriggerCreateRequest(BaseModel):
    event_name: str
    task_id: str
    filter: dict[str, Any] = Field(default_factory=dict)
    payload_template: dict[str, Any] = Field(default_factory=dict)
    active: bool = True


class EventTriggerSummary(BaseModel):
    id: UUID
    event_name: str
    task_id: str
    filter: dict[str, Any]
    payload_template: dict[str, Any]
    active: bool
    created_at: datetime


class EventIngressRequest(BaseModel):
    event_name: str
    payload: dict[str, Any] = Field(default_factory=dict)
    agent_id: UUID | None = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EventIngressResponse(BaseModel):
    runs: list["RunSummary"] = Field(default_factory=list)


class StepRunSummary(BaseModel):
    id: UUID
    run_id: UUID
    step_index: int
    step_name: str
    action_id: UUID | None
    approval_id: UUID | None
    status: str
    input: dict[str, Any]
    output: Any | None
    error: str | None


class RunSummary(BaseModel):
    id: UUID
    task_id: str
    status: str
    payload: dict[str, Any]
    output: Any | None
    error: str | None
    attempt: int
    max_attempts: int
    idempotency_key: str | None
    delay_until: datetime | None
    tags: list[str]
    metadata: dict[str, Any]
    trace_id: str | None
    agent_id: UUID | None
    priority: int
    queue_name: str
    scheduled_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


class RunDetail(RunSummary):
    steps: list[StepRunSummary] = Field(default_factory=list)


class ScheduleCreateRequest(BaseModel):
    task_id: str
    cron: str
    timezone: str = "UTC"
    payload: dict[str, Any] = Field(default_factory=dict)
    active: bool = True
    deduplication_key: str | None = None


class ScheduleUpdateRequest(BaseModel):
    cron: str | None = None
    timezone: str | None = None
    payload: dict[str, Any] | None = None
    active: bool | None = None
    deduplication_key: str | None = None


class ScheduleSummary(BaseModel):
    id: UUID
    task_id: str
    cron: str
    timezone: str
    payload: dict[str, Any]
    active: bool
    deduplication_key: str | None
    next_run_at: datetime | None
    last_run_at: datetime | None
    created_at: datetime


class WaitCompleteRequest(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class WaitTokenSummary(BaseModel):
    id: UUID
    run_id: UUID
    step_id: UUID | None
    status: str
    timeout_at: datetime | None
    data: dict[str, Any]
    completed_at: datetime | None


class QueueStatus(BaseModel):
    name: str
    depth: int
    paused: bool
    concurrency_limit: int


class QueuePauseRequest(BaseModel):
    paused: bool = True

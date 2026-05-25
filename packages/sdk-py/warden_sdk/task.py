"""Task orchestration for Warden.

Provides ``@task`` registration, an in-memory ``TaskRegistry``, and async
helpers to trigger runs and poll waitpoints against ``WARDEN_API_URL``.
"""

from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar
from uuid import UUID

import httpx

F = TypeVar("F", bound=Callable[..., Any])

_TERMINAL_STATUSES = frozenset(
    {"completed", "canceled", "failed", "timed_out", "crashed", "expired"}
)

# Fallback when run metadata API is unavailable.
_stub_metadata: dict[str, dict[str, Any]] = {}


def _default_api() -> str:
    return os.environ.get("WARDEN_API_URL", "http://localhost:8001")


@dataclass
class RetryConfig:
    max_attempts: int = 3


@dataclass
class QueueConfig:
    name: str = "default"
    concurrency_limit: int = 10


@dataclass
class TaskDefinition:
    id: str
    name: str
    fn: Callable[..., Any] | None = None
    description: str = ""
    retry_config: RetryConfig = field(default_factory=RetryConfig)
    queue_config: QueueConfig = field(default_factory=QueueConfig)
    steps: list[dict[str, Any]] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "retry_config": {"max_attempts": self.retry_config.max_attempts},
            "queue_config": {
                "name": self.queue_config.name,
                "concurrency_limit": self.queue_config.concurrency_limit,
            },
            "steps": self.steps or [],
        }


@dataclass
class TriggerOptions:
    payload: dict[str, Any] | None = None
    agent_id: UUID | str | None = None
    idempotency_key: str | None = None
    delay_seconds: int | None = None
    tags: list[str] | None = None
    metadata: dict[str, Any] | None = None
    priority: int = 0


@dataclass
class TaskRun:
    id: UUID
    task_id: str
    status: str
    payload: dict[str, Any] = field(default_factory=dict)
    output: Any = None
    error: str | None = None
    attempt: int = 1
    max_attempts: int = 3
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    trace_id: str | None = None
    agent_id: UUID | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskRun":
        agent_raw = data.get("agent_id")
        return cls(
            id=UUID(str(data["id"])),
            task_id=data["task_id"],
            status=data["status"],
            payload=data.get("payload") or {},
            output=data.get("output"),
            error=data.get("error"),
            attempt=int(data.get("attempt") or 1),
            max_attempts=int(data.get("max_attempts") or 3),
            tags=list(data.get("tags") or []),
            metadata=dict(data.get("metadata") or data.get("run_metadata") or {}),
            trace_id=data.get("trace_id"),
            agent_id=UUID(str(agent_raw)) if agent_raw else None,
        )


@dataclass
class Waitpoint:
    id: UUID
    run_id: UUID
    status: str
    data: dict[str, Any] = field(default_factory=dict)
    timeout_at: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Waitpoint":
        return cls(
            id=UUID(str(data["id"])),
            run_id=UUID(str(data["run_id"])),
            status=data["status"],
            data=dict(data.get("data") or {}),
            timeout_at=data.get("timeout_at"),
        )


class TaskRegistry:
    """In-memory registry of ``@task`` definitions."""

    def __init__(self) -> None:
        self._tasks: dict[str, TaskDefinition] = {}

    def register(self, definition: TaskDefinition) -> None:
        self._tasks[definition.id] = definition

    def get(self, task_id: str) -> TaskDefinition | None:
        return self._tasks.get(task_id)

    def all(self) -> list[TaskDefinition]:
        return list(self._tasks.values())

    def clear(self) -> None:
        self._tasks.clear()


registry = TaskRegistry()


def _coerce_retry(value: RetryConfig | dict[str, Any] | None) -> RetryConfig:
    if value is None:
        return RetryConfig()
    if isinstance(value, RetryConfig):
        return value
    return RetryConfig(max_attempts=int(value.get("max_attempts", 3)))


def _coerce_queue(value: QueueConfig | dict[str, Any] | None) -> QueueConfig:
    if value is None:
        return QueueConfig()
    if isinstance(value, QueueConfig):
        return value
    return QueueConfig(
        name=str(value.get("name", "default")),
        concurrency_limit=int(value.get("concurrency_limit", 10)),
    )


def task(
    task_id: str | None = None,
    *,
    name: str | None = None,
    description: str = "",
    retry: RetryConfig | dict[str, Any] | None = None,
    queue: QueueConfig | dict[str, Any] | None = None,
    steps: list[dict[str, Any]] | None = None,
) -> Callable[[F], F]:
    """Register a task definition in the local registry."""

    def decorator(fn: F) -> F:
        resolved_id = task_id or fn.__name__
        definition = TaskDefinition(
            id=resolved_id,
            name=name or resolved_id.replace("-", " ").replace("_", " ").title(),
            fn=fn,
            description=description,
            retry_config=_coerce_retry(retry),
            queue_config=_coerce_queue(queue),
            steps=steps,
        )
        registry.register(definition)
        setattr(fn, "_warden_task", definition)
        return fn

    return decorator


def _trigger_body(
    *,
    payload: dict[str, Any] | None,
    agent_id: UUID | str | None,
    idempotency_key: str | None,
    delay_seconds: int | None,
    tags: list[str] | None,
    metadata: dict[str, Any] | None,
    priority: int,
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "payload": payload or {},
        "priority": priority,
    }
    if agent_id is not None:
        body["agent_id"] = str(agent_id)
    if idempotency_key is not None:
        body["idempotency_key"] = idempotency_key
    if delay_seconds is not None:
        body["delay_seconds"] = delay_seconds
    if tags:
        body["tags"] = tags
    if metadata:
        body["metadata"] = metadata
    return body


async def _request(
    method: str,
    path: str,
    *,
    body: dict[str, Any] | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> httpx.Response:
    if client is not None:
        if method == "GET":
            resp = await client.get(path)
        elif method == "PATCH":
            resp = await client.patch(path, json=body or {})
        else:
            resp = await client.post(path, json=body or {})
        resp.raise_for_status()
        return resp

    base = api_url or _default_api()
    async with httpx.AsyncClient(base_url=base, timeout=30.0) as ephemeral:
        if method == "GET":
            resp = await ephemeral.get(path)
        elif method == "PATCH":
            resp = await ephemeral.patch(path, json=body or {})
        else:
            resp = await ephemeral.post(path, json=body or {})
        resp.raise_for_status()
        return resp


async def trigger(
    task_id: str,
    *,
    payload: dict[str, Any] | None = None,
    agent_id: UUID | str | None = None,
    idempotency_key: str | None = None,
    delay_seconds: int | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    priority: int = 0,
    options: TriggerOptions | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> TaskRun:
    """Enqueue a task run and return immediately."""
    if options is not None:
        payload = options.payload if payload is None else payload
        agent_id = options.agent_id if agent_id is None else agent_id
        idempotency_key = options.idempotency_key if idempotency_key is None else idempotency_key
        delay_seconds = options.delay_seconds if delay_seconds is None else delay_seconds
        tags = options.tags if tags is None else tags
        metadata = options.metadata if metadata is None else metadata
        priority = options.priority

    body = _trigger_body(
        payload=payload,
        agent_id=agent_id,
        idempotency_key=idempotency_key,
        delay_seconds=delay_seconds,
        tags=tags,
        metadata=metadata,
        priority=priority,
    )
    resp = await _request(
        "POST",
        f"/v1/tasks/{task_id}/trigger",
        body=body,
        api_url=api_url,
        client=client,
    )
    return TaskRun.from_dict(resp.json())


async def batch_trigger(
    task_id: str,
    items: list[dict[str, Any]],
    *,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[TaskRun]:
    """Trigger multiple runs for the same task."""
    resp = await _request(
        "POST",
        f"/v1/tasks/{task_id}/batch-trigger",
        body={"items": items},
        api_url=api_url,
        client=client,
    )
    data = resp.json()
    runs = data.get("runs") if isinstance(data, dict) else data
    return [TaskRun.from_dict(item) for item in runs]


async def get_run(
    run_id: UUID | str,
    *,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> TaskRun:
    resp = await _request(
        "GET",
        f"/v1/runs/{run_id}",
        api_url=api_url,
        client=client,
    )
    return TaskRun.from_dict(resp.json())


async def list_runs(
    *,
    task_id: str | None = None,
    status: str | None = None,
    limit: int = 50,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> list[TaskRun]:
    params: list[str] = [f"limit={limit}"]
    if task_id:
        params.append(f"task_id={task_id}")
    if status:
        params.append(f"status={status}")
    query = "&".join(params)
    resp = await _request(
        "GET",
        f"/v1/runs?{query}",
        api_url=api_url,
        client=client,
    )
    data = resp.json()
    runs = data.get("runs") if isinstance(data, dict) else data
    return [TaskRun.from_dict(item) for item in runs]


async def trigger_and_wait(
    task_id: str,
    *,
    payload: dict[str, Any] | None = None,
    timeout: float = 900.0,
    poll_interval: float = 2.0,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
    **kwargs: Any,
) -> TaskRun:
    """Trigger a run and block until it reaches a terminal status."""
    run = await trigger(
        task_id,
        payload=payload,
        api_url=api_url,
        client=client,
        **kwargs,
    )
    return await wait_for_run(
        run.id,
        timeout=timeout,
        poll_interval=poll_interval,
        api_url=api_url,
        client=client,
    )


async def wait_for_run(
    run_id: UUID | str,
    *,
    timeout: float = 900.0,
    poll_interval: float = 2.0,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> TaskRun:
    """Poll a run until it reaches a terminal status."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        run = await get_run(run_id, api_url=api_url, client=client)
        if run.status in _TERMINAL_STATUSES:
            return run
        await asyncio.sleep(poll_interval)
    raise TimeoutError(f"Run {run_id} did not finish within {timeout}s")


async def wait_for_token(
    token_id: UUID | str,
    *,
    timeout: float = 900.0,
    poll_interval: float = 2.0,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> Waitpoint:
    """Poll a waitpoint until it is completed."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        resp = await _request(
            "GET",
            f"/v1/waitpoints/{token_id}",
            api_url=api_url,
            client=client,
        )
        waitpoint = Waitpoint.from_dict(resp.json())
        if waitpoint.status == "completed":
            return waitpoint
        if waitpoint.status in {"expired", "canceled"}:
            raise RuntimeError(f"Waitpoint {token_id} ended with status {waitpoint.status}")
        await asyncio.sleep(poll_interval)
    raise TimeoutError(f"Waitpoint {token_id} not completed within {timeout}s")


async def complete_waitpoint(
    token_id: UUID | str,
    *,
    data: dict[str, Any] | None = None,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> Waitpoint:
    resp = await _request(
        "POST",
        f"/v1/waitpoints/{token_id}/complete",
        body={"data": data or {}},
        api_url=api_url,
        client=client,
    )
    return Waitpoint.from_dict(resp.json())


async def set_run_metadata(
    run_id: UUID | str,
    metadata: dict[str, Any],
    *,
    merge: bool = True,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Set run metadata via API, or fall back to an in-process stub."""
    key = str(run_id)
    try:
        resp = await _request(
            "PATCH",
            f"/v1/runs/{run_id}/metadata",
            body={"metadata": metadata, "merge": merge},
            api_url=api_url,
            client=client,
        )
        data = resp.json()
        return dict(data.get("metadata") or data.get("run_metadata") or {})
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code not in {404, 405, 501}:
            raise
        if merge:
            existing = _stub_metadata.get(key, {})
            _stub_metadata[key] = {**existing, **metadata}
        else:
            _stub_metadata[key] = dict(metadata)
        return _stub_metadata[key]


async def get_run_metadata(
    run_id: UUID | str,
    *,
    api_url: str | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    """Read run metadata from API, or fall back to the in-process stub."""
    key = str(run_id)
    try:
        run = await get_run(run_id, api_url=api_url, client=client)
        return run.metadata
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code not in {404, 405, 501}:
            raise
        return dict(_stub_metadata.get(key, {}))

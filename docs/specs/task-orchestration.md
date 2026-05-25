# Task Orchestration Architecture

> **Orchestrator executes; Warden governs.**  
> Task runs carry identity and lifecycle; every consequential step is gated through the existing action/approval pipeline.

---

## Design principle

```
┌─────────────────────────────────────────────────────────────┐
│  Worker (apps/worker) — consumes queue, executes steps       │
└──────────────────────────┬──────────────────────────────────┘
                           │ trigger / complete / fail
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Warden Orchestrator (lifecycle + queue)                   │
│  TaskDefinition · TaskRun · StepRun · WaitToken · Schedule │
└──────────────────────────┬──────────────────────────────────┘
                           │ gated steps
                           ▼
┌─────────────────────────────────────────────────────────────┐
│  Warden Governance (existing)                                │
│  Policy · Approvals · Audit · Kill switch · Rate limits      │
└─────────────────────────────────────────────────────────────┘
```

Warden is the **accountability layer** around orchestrated work: who triggered what, which steps needed approval, and what landed in the audit ledger.

---

## Core entities

| Entity | Role | Storage |
|--------|------|---------|
| `TaskDefinition` | Registered task schema — steps, retry/queue config, TTL | Postgres |
| `TaskRun` | Single invocation — payload, status, tags, metadata, attempts | Postgres |
| `StepRun` | One step within a run — input/output, approval linkage | Postgres |
| `WaitToken` | External resume point (webhook, human, timer) | Postgres |
| `Schedule` | Cron trigger → `trigger()` with dedupe key | Postgres |
| `EventTrigger` | Maps inbound events to task triggers | Postgres |
| `Action` | Governed operation (existing) | Postgres |
| `ApprovalRequest` | Human decision (existing) | Postgres |

---

## Run lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: register (no queue)
    [*] --> delayed: trigger(delay_seconds)
    [*] --> queued: trigger(immediate)
    delayed --> queued: promote_delayed_runs()
    queued --> executing: worker claims
    executing --> waiting: create_wait_token()
    executing --> waiting_approval: policy require_approval
    waiting --> queued: complete_wait_token()
    waiting_approval --> queued: resume_after_approval(approved)
    waiting_approval --> failed: resume_after_approval(denied)
    executing --> completed: mark_completed()
    executing --> queued: mark_failed(retry=true)
    executing --> failed: mark_failed(retry=false)
    queued --> expired: expire_stale_runs()
    executing --> timed_out: max_duration / wait timeout
    executing --> crashed: stale heartbeat
    executing --> canceled: cancel_run()
    completed --> [*]
    failed --> [*]
    canceled --> [*]
    expired --> [*]
```

Events publish to Redis channel `warden:runs:events` and stream via `GET /v1/runs/stream/events`.

---

## `run_id` ↔ `action_id` linkage

Every orchestrated step that touches the outside world passes through Warden governance:

```
TaskRun (run_id)
  └── StepRun (step_id, step_name)
        └── Action (action_id)     ← POST /v1/actions/request
              └── ApprovalRequest (approval_id)   ← if require_approval
```

Parent/child runs are tracked via `metadata.parent_run_id` and `metadata.root_run_id`.

### Step execution flow

1. Worker picks run from `warden:runs:queue` (Redis Stream).
2. For each step, orchestrator creates an `Action` with `run_id`, `step_id`, and `step_index` in payload.
3. Policy evaluates → `allow` | `require_approval` | `block`.
4. On approval decision, `decide_approval` calls `resume_after_approval` and re-queues the run.

---

## Approval as wait token

Human approval maps onto the same pause/resume primitive as generic wait tokens:

| Pause | Resume | Deny |
|-------|--------|------|
| `mark_waiting_approval()` | `resume_after_approval(approved=True)` | `resume_after_approval(approved=False)` |

Generic waits use `POST /v1/runs/{id}/waits` and `POST /v1/waitpoints/{id}/complete`.

---

## API surface

| Area | Endpoints |
|------|-----------|
| Tasks | `POST/GET /v1/tasks`, `POST /v1/tasks/{id}/trigger`, `POST /v1/tasks/{id}/batch-trigger` |
| Runs | `GET /v1/runs`, `GET /v1/runs/{id}`, cancel/replay, `PATCH /v1/runs/{id}/metadata`, `POST /v1/runs/{id}/tags` |
| Events | `POST/GET /v1/triggers`, `POST /v1/triggers/events` |
| Schedules | CRUD `/v1/schedules` |
| Queues | `GET /v1/queues`, pause/resume |
| Live | `GET /v1/runs/stream/events` |

---

## Queue and concurrency

| Mechanism | Redis key / channel |
|-----------|---------------------|
| Job dispatch | Stream `warden:runs:queue` |
| Live events | Pub/sub `warden:runs:events` |
| Concurrency | `warden:runs:concurrency:{queue_name}` |
| Pause queue | `warden:queue:paused:{queue_name}` |

Worker: `make worker` or docker `worker` service. Scheduler tick runs in the same process.

---

## Seeded tasks

Migration 005 registers two default tasks:

| Task ID | Steps | Use case |
|---------|-------|----------|
| `payment-flow` | validate → send-payment → notify-finance | Demo with `$5000` payload hits approval |
| `notify-vendor` | send notification | Simple governed notification |

## Python SDK

```python
from warden_sdk import task, trigger, trigger_and_wait, batch_trigger

@task("my-task", retry={"max_attempts": 3})
async def my_task(payload: dict): ...

run = await trigger("payment-flow", payload={"amount": 5000}, tags=["demo"])
runs = await batch_trigger("notify-vendor", items=[{"payload": {"to": "a"}}, {"payload": {"to": "b"}}])
finished = await trigger_and_wait("payment-flow", payload={"amount": 50})
```

Set `WARDEN_API_URL=http://localhost:8001` (default).

## Event triggers

Register a mapping, then ingest events:

```bash
# Register: invoice.paid → notify-vendor (only USD)
curl -X POST http://localhost:8001/v1/triggers \
  -d '{"event_name":"invoice.paid","task_id":"notify-vendor","filter":{"currency":"USD"}}'

# Fire event
curl -X POST http://localhost:8001/v1/triggers/events \
  -d '{"event_name":"invoice.paid","payload":{"currency":"USD","vendor":"acme"}}'
```

## Run statuses

| Status | Meaning |
|--------|---------|
| `pending` | Created, not queued |
| `delayed` | Waiting for `delay_until` |
| `queued` | On Redis stream |
| `executing` | Worker claimed |
| `waiting` | Blocked on wait token |
| `waiting_approval` | Blocked on human approval (Inbox) |
| `completed` | Success |
| `failed` | Exhausted retries or hard fail |
| `canceled` | User cancel |
| `timed_out` | Max duration or wait timeout |
| `crashed` | Stale worker heartbeat |
| `expired` | TTL exceeded |

## Troubleshooting

| Symptom | Check |
|---------|-------|
| Run stuck in `queued` | Worker running? `docker compose ps worker` or `make worker` |
| Run stuck in `waiting_approval` | Approve in Inbox or `POST /v1/approvals/{id}/decide` |
| No live updates on dashboard | Redis up; SSE at `/v1/runs/stream/events` |
| Schedule not firing | Worker scheduler tick; check `next_run_at` on schedule |

## Related docs

- [Worker README](../../apps/worker/README.md)
- [Deploy guide](../../deploy/README.md)
- [Root README](../../README.md)

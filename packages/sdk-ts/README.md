# Warden SDK (TypeScript)

TypeScript SDK for Warden — `@warden/guard` decorator and client.

**Status:** Phase 2 — not yet scaffolded.

## Planned task orchestration (Python SDK)

The Python SDK (`warden-sdk`) ships task orchestration in
`warden_sdk.task`. The TypeScript package will mirror the same surface when
scaffolded:

| Python (`warden_sdk.task`) | Planned TS (`@warden/tasks`) |
|---|---|
| `@task` decorator | `task({ id, retry, queue })` helper |
| `TaskRegistry` / `registry` | `TaskRegistry` singleton |
| `trigger()` | `trigger(taskId, options)` |
| `trigger_and_wait()` | `triggerAndWait(taskId, options)` |
| `batch_trigger()` | `batchTrigger(taskId, items)` |
| `wait_for_token()` | `waitForToken(tokenId)` |
| `set_run_metadata()` / `get_run_metadata()` | `setRunMetadata()` / `getRunMetadata()` |
| `TriggerOptions.tags` | `TriggerOptions.tags` |

REST endpoints (shared by Python SDK, MCP gateway, and dashboard):

- `POST /v1/tasks/{id}/trigger` — enqueue a run (payload, tags, metadata, delay)
- `POST /v1/tasks/{id}/batch-trigger` — batch enqueue
- `GET /v1/runs`, `GET /v1/runs/{id}` — list / fetch runs
- `GET /v1/waitpoints/{id}`, `POST /v1/waitpoints/{id}/complete` — HITL waits
- `PATCH /v1/runs/{id}/metadata` — run metadata (optional; SDK stubs locally if missing)

`WardenAgent.trigger_task()` in Python will map to a `WardenClient.triggerTask()`
method on the TS client once the package is initialized.

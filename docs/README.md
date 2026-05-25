# Warden Documentation

Central index for specs, research, and operational guides.

## Getting started

1. [Root README](../README.md) — quick start, make commands, dashboard map
2. [Deploy guide](../deploy/README.md) — Docker Compose services and env vars
3. [Worker README](../apps/worker/README.md) — queue consumer + scheduler

## Specifications

| Spec | Description |
|------|-------------|
| [Task orchestration](specs/task-orchestration.md) | Tasks, runs, worker, queues, events, waits |
| [Memory governance](specs/trustagent-memory-governance.md) | TrustAgent §2.2 — context, assertions, writes |

## Research program

Start here: **[Research README](research/README.md)**

| Document | Description |
|----------|-------------|
| [Architecture](research/architecture.md) | System design, TrustAgent module mapping |
| [Threat taxonomy](research/threat-taxonomy.md) | Threats → Warden controls |
| [Benchmarks](research/benchmarks.md) | Evaluation scenarios (MEM-*, TOOL-*, BRAIN-*) |
| [Roadmap](research/roadmap.md) | Research milestones |

## Packages & adapters

| Package | Path |
|---------|------|
| Python SDK | [packages/sdk-py/README.md](../packages/sdk-py/README.md) — `@guard`, `@task`, `WardenAgent` |
| TypeScript SDK | `packages/sdk-ts/README.md` — planned |
| MCP gateway | `apps/gateway/` |
| TrustAgent adapter | `packages/adapters/trustagent/README.md` |
| Hermes / OpenClaw | `packages/adapters/README.md` |

## Scripts

| Script | Command | Purpose |
|--------|---------|---------|
| `demo_payment_flow.py` | `make demo` | Governance approval flow |
| `demo_memory_governance.py` | `make demo-memory` | Memory threat scenarios |
| `demo_orchestrator_flow.py` | `make demo-orchestrator` | Task run with auto-approval |
| `run_trustagent_benchmark.py` | `make benchmark-trustagent` | Full evaluation suite |

## API quick reference

### Governance

- `POST /v1/actions/request` — policy gate
- `POST /v1/actions/batch-evaluate` — plan-level review
- `GET /v1/approvals` · `POST /v1/approvals/{id}/decide`
- `GET /v1/approvals/stream/events` — live approval SSE
- `GET /v1/audit/events` · `GET /v1/audit/verify`

### Memory

- `POST /v1/memory/context/register`
- `POST /v1/memory/retrieve/evaluate`
- `POST /v1/memory/writes/request`

### Orchestrator

- `POST/GET /v1/tasks` · `POST /v1/tasks/{id}/trigger` · `POST /v1/tasks/{id}/batch-trigger`
- `GET /v1/runs` · `GET /v1/runs/{id}` · cancel/replay/metadata/tags
- `POST/GET /v1/triggers` · `POST /v1/triggers/events`
- CRUD `/v1/schedules`
- `GET /v1/queues` · pause/resume
- `POST /v1/runs/{id}/waits` · `POST /v1/waitpoints/{id}/complete`
- `GET /v1/runs/stream/events` — live run SSE

### Research

- `GET /v1/research/taxonomy`
- `POST /v1/evaluation/runs`
- `GET /v1/reports/experiment/latest`

**Full interactive API:** http://localhost:8001/docs

## Database migrations

Alembic migrations live in `apps/core/alembic/versions/`:

| Revision | Tables |
|----------|--------|
| 001 | Core schema (agents, actions, approvals, audit) |
| 002 | Agent runtime (rate limits, traces) |
| 003 | Memory governance |
| 004 | Evaluation runs |
| 005 | Orchestrator (tasks, runs, schedules, waits) |
| 006 | Event triggers |

Run: `make migrate` or `cd apps/core && alembic upgrade head`

## Dashboard routes

See [root README § Dashboard pages](../README.md#dashboard-pages).

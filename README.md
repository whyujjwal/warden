# Warden — AI Agent Control Plane

**The oversight & accountability system of record for AI agents.**

Framework-agnostic, open-source, MCP-native. Controls what agents are *allowed* to do, records what they *did*, and tracks *who* approved it.

## Architecture

```
Agents ──► SDK / MCP Gateway / REST ──► Warden Core (FastAPI)
                                              │
Humans ──► Web Dashboard (Next.js) ◄──────────┤ Policy · Approvals · Ledger · Kill Switch
                                              │
                                         Postgres + Redis
                                              ▲
Worker ── queue consumer + cron scheduler ────┘
         (task runs, schedules, retries)
```

## Documentation

| Doc | Description |
|-----|-------------|
| [docs/README.md](docs/README.md) | Documentation index |
| [Task orchestration](docs/specs/task-orchestration.md) | Tasks, runs, worker, queues, events |
| [Memory governance](docs/specs/trustagent-memory-governance.md) | TrustAgent §2.2 controls |
| [Research program](docs/research/README.md) | Threat taxonomy, benchmarks, roadmap |
| [Deploy](deploy/README.md) | Docker Compose services and configuration |
| [Worker](apps/worker/README.md) | Run queue consumer + scheduler |

## Quick start (full stack)

```bash
cp .env.example .env
make up          # postgres, redis, core, web, worker
make migrate     # if core started before migrations existed
```

| Service | URL | Notes |
|---------|-----|-------|
| **Dashboard** | http://localhost:3001 | Next.js UI |
| Core API | http://localhost:8001 | FastAPI + OpenAPI |
| API docs | http://localhost:8001/docs | Interactive Swagger |
| Worker | (background) | Consumes `warden:runs:queue` |
| Postgres | localhost:5432 | `warden` / `warden` |
| Redis | localhost:6379 | Streams + pub/sub |

Optional profiles:

```bash
docker compose --profile gateway up -d   # MCP gateway
docker compose --profile proxy up -d     # OpenAI-compatible proxy on :9000
```

## Make commands

| Command | Purpose |
|---------|---------|
| `make up` | Start full stack (includes worker) |
| `make down` | Stop all services |
| `make migrate` | Run Alembic migrations in core container |
| `make logs` | Tail core + web logs |
| `make test` | Backend pytest suite |
| `make lint` | Ruff check + format |
| `make web-dev` | Next.js dev server on `:3001` |
| `make web-build` | Production frontend build |
| `make demo` | Payment approval CLI demo |
| `make demo-memory` | Memory governance demo |
| `make demo-orchestrator` | Task run demo (`payment-flow`) |
| `make benchmark-trustagent` | Full TrustAgent scenario suite |
| `make worker` | Run worker locally (outside Docker) |

## End-to-end demos

### Governance (UI)

1. Open **http://localhost:3001/simulate**
2. Click **High-value payment ($5k)**
3. Go to **Inbox** → Approve or Deny
4. Check **Audit** for hash-chained events

Or via CLI:

```bash
make demo
```

### Orchestrator

```bash
make demo-orchestrator
# Triggers seeded task payment-flow; auto-approves when policy requires it
# Watch progress at http://localhost:3001/runs
```

### Memory governance

```bash
make demo-memory
make benchmark-trustagent
```

## Dashboard pages

| Page | Path | Purpose |
|------|------|---------|
| Control Tower | `/` | Stats, pending approvals, audit, **live SSE** (approvals + runs) |
| Inbox | `/inbox` | Approve/deny gated actions |
| Fleet | `/agents` | Registered agents + rate-limit meters |
| Agent detail | `/agents/[id]` | Action history, rate limit, traces |
| Traces | `/traces` | Multi-step runs grouped by `trace_id` |
| Trace detail | `/traces/[id]` | Timeline of actions in one run |
| Policies | `/policies` | View/edit rules, dry-run evaluator |
| Audit | `/audit` | Hash-chained ledger explorer |
| Kill Switch | `/killswitch` | Global halt + agent quarantine |
| Simulate | `/simulate` | Trigger test actions |
| Sessions | `/sessions` | Agent session memory risk |
| Memory | `/memory` | Governed semantic assertions |
| Threats | `/threats` | TrustAgent threat matrix |
| Research | `/research` | Benchmark scenarios + evaluation |
| Reports | `/reports` | Exportable experiment reports |
| **Tasks** | `/tasks` | Task definitions + trigger test |
| **Runs** | `/runs` | Run list with status/tag filters |
| **Run detail** | `/runs/[id]` | Step timeline, linked actions/approvals |
| **Schedules** | `/schedules` | Cron schedules CRUD |
| **Queues** | `/queues` | Queue depth, pause/resume |

## Orchestrator

Multi-step task orchestration with policy and approval on every gated step.

| Feature | API |
|---------|-----|
| Task definitions | `POST/GET /v1/tasks` |
| Trigger / batch | `POST /v1/tasks/{id}/trigger` · `POST /v1/tasks/{id}/batch-trigger` |
| Event triggers | `POST/GET /v1/triggers` · `POST /v1/triggers/events` |
| Runs | `GET /v1/runs` · `GET /v1/runs/{id}` · cancel/replay/metadata/tags |
| Schedules | CRUD `/v1/schedules` |
| Wait tokens | `POST /v1/runs/{id}/waits` · `POST /v1/waitpoints/{id}/complete` |
| Queues | `GET /v1/queues` · pause/resume |
| Live runs | `GET /v1/runs/stream/events` |

**Seeded tasks** (migration 005): `payment-flow`, `notify-vendor`

```bash
curl -X POST http://localhost:8001/v1/tasks/payment-flow/trigger \
  -H "Content-Type: application/json" \
  -d '{"payload":{"amount":5000},"agent_id":"550e8400-e29b-41d4-a716-446655440000","tags":["demo"]}'

# Event-driven trigger (register mapping first)
curl -X POST http://localhost:8001/v1/triggers \
  -H "Content-Type: application/json" \
  -d '{"event_name":"invoice.paid","task_id":"notify-vendor","filter":{"currency":"USD"}}'

curl -X POST http://localhost:8001/v1/triggers/events \
  -H "Content-Type: application/json" \
  -d '{"event_name":"invoice.paid","payload":{"currency":"USD","invoice_id":"INV-42"}}'
```

See [docs/specs/task-orchestration.md](docs/specs/task-orchestration.md).

## TrustAgent memory governance

Inspired by the [TrustAgent survey](https://github.com/Ymm-cll/TrustAgent) memory threat taxonomy. Warden is the **accountability layer** — not a RAG engine.

| Layer | Store | Threat addressed |
|-------|-------|------------------|
| Working | `memory_context_refs` | Privacy leakage, misuse |
| Episodic | `actions` + `audit_events` | Action provenance |
| Semantic | `memory_assertions` | Memory poisoning |

```bash
curl -X POST http://localhost:8001/v1/memory/context/register \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","session_id":"sess-1","content":"user asked about invoice","turn_index":3,"pii_labels":["financial"]}'
```

See [docs/specs/trustagent-memory-governance.md](docs/specs/trustagent-memory-governance.md).

## Agent runtime features

| Feature | Endpoint / mechanism |
|---------|----------------------|
| Idempotency | `Idempotency-Key` header or `idempotency_key` field |
| Trace context | `trace_id` / `parent_trace_id` / `session_id` / `reasoning` |
| Risk scoring | `risk_score` 0.0–1.0 on every action |
| Batch evaluation | `POST /v1/actions/batch-evaluate` |
| Rate limits | Per-agent Redis sliding window; `429` + `Retry-After` |
| Webhook callbacks | `callback_url` + HMAC `X-Warden-Signature` |
| Approvals SSE | `GET /v1/approvals/stream/events` |
| Runs SSE | `GET /v1/runs/stream/events` |
| Kill switch | Global + per-agent |

## API highlights

```bash
# Policy gate
curl -X POST http://localhost:8001/v1/actions/request \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","type":"payment.send","payload":{"amount":5000}}'

curl http://localhost:8001/v1/approvals
curl -X POST http://localhost:8001/v1/approvals/{id}/decide \
  -H "Content-Type: application/json" -d '{"approved": true}'
curl http://localhost:8001/v1/audit/verify
```

Full reference: http://localhost:8001/docs

## MCP Gateway

```bash
docker compose --profile gateway up -d
```

```json
{
  "mcpServers": {
    "warden": {
      "command": "warden-gateway",
      "env": { "WARDEN_CORE_URL": "http://localhost:8001" }
    }
  }
}
```

**Tools:** `request_action`, `check_approval`, `report_outcome`, `batch_evaluate`, `get_policy`, `evaluate_policy`, `get_rate_limit`, `register_memory_context`, `check_memory_retrieval`, `propose_memory_write`, `trigger_task`, `get_run`, `list_runs`, `complete_waitpoint`

## Python SDK

Install from repo:

```bash
cd packages/sdk-py && pip install -e .
```

### Session-scoped agent client

```python
from warden_sdk import WardenAgent, WardenBlocked, WardenDenied

async with WardenAgent("billing-bot") as agent:
    async with agent.trace():
        result = await agent.guarded(
            "payment.send",
            payload={"amount": 5000, "to": "vendor"},
            reasoning="Pay invoice INV-42",
            idempotency_key="inv-42",
            wait=True,
        )
        await agent.report(result.action_id, success=True, latency_ms=120)
```

### Task orchestration

```python
from warden_sdk import task, trigger, trigger_and_wait, registry

@task("notify-vendor", retry={"max_attempts": 3}, tags=["notifications"])
async def notify_vendor(payload: dict): ...

run = await trigger("payment-flow", payload={"amount": 5000}, tags=["urgent"])
finished = await trigger_and_wait("notify-vendor", payload={"to": "acme"})

async with WardenAgent("billing-bot") as agent:
    run = await agent.trigger_task("payment-flow", {"amount": 5000})
```

### Decorator

```python
from warden_sdk import guard

@guard(action="payment.send", wait=True)
async def send_payment(to: str, amount: float):
    ...
```

## Harness integrations

| Integration | How |
|-------------|-----|
| MCP gateway | `docker compose --profile gateway up -d` |
| OpenAI proxy | `docker compose --profile proxy up -d` → `:9000` |
| Webhook callbacks | `callback_url` on action/approval; HMAC verified |
| TrustAgent adapter | [packages/adapters/trustagent/README.md](packages/adapters/trustagent/README.md) |

## Environment variables

See [.env.example](.env.example). Key settings:

| Variable | Default | Purpose |
|----------|---------|---------|
| `WEB_PORT` | `3001` | Dashboard port |
| `CORE_PORT` | `8001` | API port |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8001` | Browser → API |
| `DATABASE_URL` | local postgres | SQLAlchemy async URL |
| `REDIS_URL` | `redis://localhost:6379/0` | Queue + cache |
| `WARDEN_SECRET_KEY` | `dev-secret` | HMAC / signing |
| `WARDEN_WORKER_ID` | `worker-1` | Worker consumer name |
| `WARDEN_SCHEDULER_INTERVAL_SECONDS` | `30` | Cron tick interval |
| `SLACK_WEBHOOK_URL` | — | Approval notifications |

## Repo structure

```
warden/
├── apps/
│   ├── core/       # FastAPI engine + orchestrator + Alembic
│   ├── web/        # Next.js dashboard
│   ├── worker/     # Run queue consumer + scheduler
│   ├── gateway/    # MCP gateway
│   └── proxy/      # OpenAI-compatible proxy (optional)
├── packages/
│   ├── sdk-py/     # @guard + @task + WardenAgent
│   ├── sdk-ts/     # Planned TypeScript SDK
│   └── adapters/   # TrustAgent, Hermes, OpenClaw
├── docs/
│   ├── research/   # Threat taxonomy, benchmarks
│   └── specs/      # Orchestration, memory governance
├── scripts/        # Demo + benchmark scripts
├── deploy/         # Deployment notes
└── docker-compose.yml
```

## Development

```bash
make test          # 49+ backend tests
make lint          # ruff
make web-dev       # frontend (API must be running)
make web-build     # verify production build

# Local worker (when not using Docker worker service)
make worker
```

## Research program

Warden implements the [TrustAgent survey](https://arxiv.org/abs/2503.09648) as executable governance — see [docs/research/](docs/research/README.md).

```bash
curl http://localhost:8001/v1/research/taxonomy
curl http://localhost:8001/v1/reports/experiment/latest
```

## License

AGPL-3.0 — see [LICENSE](LICENSE).

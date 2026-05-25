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
```

## Quick start (full stack)

```bash
cp .env.example .env
make up
```

| Service | URL |
|---------|-----|
| **Dashboard** | http://localhost:3001 |
| Core API | http://localhost:8001 |
| API docs | http://localhost:8001/docs |
| Postgres | localhost:5432 |
| Redis | localhost:6379 |

## End-to-end demo (UI)

1. Open **http://localhost:3001/simulate**
2. Click **High-value payment ($5k)**
3. Go to **Inbox** → Approve or Deny
4. Check **Audit** for hash-chained events

Or via CLI:

```bash
make demo
# Approve in another terminal when prompted, or use the Inbox UI
```

## Dashboard pages

| Page | Path | Purpose |
|------|------|---------|
| Control Tower | `/` | Stats, pending approvals, recent audit, **live SSE updates** |
| Inbox | `/inbox` | Approve/deny gated actions (with risk bars + reasoning) |
| Fleet | `/agents` | Registered agents + rate-limit meters |
| Agent detail | `/agents/[id]` | Action history, rate limit, recent traces |
| Traces | `/traces` | Multi-step agent runs grouped by `trace_id` |
| Trace detail | `/traces/[id]` | Timeline of all actions in one agent run |
| Policies | `/policies` | View/edit rules, dry-run evaluator (with risk score) |
| Audit | `/audit` | Hash-chained ledger explorer |
| Kill Switch | `/killswitch` | Global halt + agent quarantine |
| Simulate | `/simulate` | Trigger test actions (with idempotency + trace links) |
| **Sessions** | `/sessions` | Agent session memory risk, turn counts, context refs |
| **Memory** | `/memory` | Governed semantic assertions with trust scores |
| **Threats** | `/threats` | TrustAgent threat matrix + live audit activity |
| **Research** | `/research` | Benchmark scenarios, run evaluation, metrics |
| **Reports** | `/reports` | Exportable experiment reports (JSON) |
| **Tasks** | `/tasks` | Task definitions (orchestrator — *planned*) |
| **Runs** | `/runs` | Task run explorer (orchestrator — *planned*) |
| **Schedules** | `/schedules` | Cron schedules (orchestrator — *planned*) |

## Research program

Warden implements the [TrustAgent](https://github.com/Ymm-cll/TrustAgent) survey (Yu et al., arXiv:2503.09648) as **executable governance** — see [`docs/research/`](docs/research/README.md).

```bash
make demo-memory              # memory threat demo
make benchmark-trustagent     # full scenario suite
curl http://localhost:8001/v1/research/taxonomy
curl http://localhost:8001/v1/reports/experiment/latest
```

## TrustAgent memory governance

Inspired by the [TrustAgent survey](https://github.com/Ymm-cll/TrustAgent) memory threat taxonomy (poisoning, privacy leakage, short-term misuse). Warden is the **accountability layer** — not a RAG engine.

| Layer | Warden store | TrustAgent threat addressed |
|-------|--------------|----------------------------|
| Working | `memory_context_refs` (hash + PII labels, TTL) | Privacy leakage, misuse detection |
| Episodic | `actions` + `audit_events` + `trace_id` | Action provenance |
| Semantic | `memory_assertions` (trust_score, verification) | Memory poisoning |

```bash
# Register working-memory snapshot (hash only — no raw transcript stored)
curl -X POST http://localhost:8001/v1/memory/context/register \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","session_id":"sess-1","content":"user asked about invoice","turn_index":3,"pii_labels":["financial"]}'

# Pre-check retrieval candidates before use
curl -X POST http://localhost:8001/v1/memory/retrieve/evaluate \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","query":"vendor terms","candidates":[{"trust_score":0.3,"pii_labels":["ssn"]}]}'

# Propose governed semantic assertion
curl -X POST http://localhost:8001/v1/memory/writes/request \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","write_type":"assertion","payload":{"claim":"Vendor ACME prefers NET-30","domain":"billing","confidence":0.8}}'
```

See `docs/specs/trustagent-memory-governance.md` and `packages/adapters/trustagent/README.md`.

## Orchestrator

Warden includes **task orchestration with governance**: tasks, runs, schedules, event triggers, waits, retries, queues, and batch triggers — with policy and approval on every gated step.

| Feature | Path |
|---------|------|
| Task definitions | `POST/GET /v1/tasks` |
| Trigger / batch | `POST /v1/tasks/{id}/trigger` · `POST /v1/tasks/{id}/batch-trigger` |
| Event triggers | `POST /v1/triggers/events` · `POST/GET /v1/triggers` |
| Runs | `GET /v1/runs` · `GET /v1/runs/{id}` · cancel/replay/metadata/tags |
| Schedules | CRUD `/v1/schedules` |
| Wait tokens | `POST /v1/runs/{id}/waits` · `POST /v1/waitpoints/{id}/complete` |
| Queues | `GET /v1/queues` · pause/resume |
| Live runs | `GET /v1/runs/stream/events` |
| Governance on steps | `POST /v1/actions/request` per step |

```bash
make up && make migrate
make worker                    # queue consumer + scheduler
make demo-orchestrator         # payment-flow with auto-approval

curl -X POST http://localhost:8001/v1/tasks/payment-flow/trigger \
  -H "Content-Type: application/json" \
  -d '{"payload":{"amount":5000},"agent_id":"550e8400-e29b-41d4-a716-446655440000"}'
```

Dashboard: `/tasks` · `/runs` · `/schedules` · `/queues`

Docs: [`docs/specs/task-orchestration.md`](docs/specs/task-orchestration.md)

## Agent runtime features

| Feature | Endpoint / mechanism |
|---------|----------------------|
| **Idempotency** | `Idempotency-Key` header or `idempotency_key` field — safe retries |
| **Trace context** | `trace_id` / `parent_trace_id` / `session_id` / `reasoning` on every action |
| **Risk scoring** | `risk_score` 0.0–1.0 from rule tier + amount + sensitivity signals |
| **Batch evaluation** | `POST /v1/actions/batch-evaluate` — plan-level review before execution |
| **Rate limits** | Per-agent sliding window in Redis; `429` with `Retry-After` on overflow |
| **Webhook callbacks** | `callback_url` + HMAC `X-Warden-Signature` — harnesses pause, get notified |
| **SSE stream** | `GET /v1/approvals/stream/events` — live updates for dashboards & adapters |
| **Kill switch** | Global + per-agent; persisted in Redis; logged to ledger |

## API highlights

```bash
# Request action (policy gate)
curl -X POST http://localhost:8001/v1/actions/request \
  -H "Content-Type: application/json" \
  -d '{"agent_id":"550e8400-e29b-41d4-a716-446655440000","type":"payment.send","payload":{"amount":5000}}'

# Approval inbox
curl http://localhost:8001/v1/approvals

# Approve
curl -X POST http://localhost:8001/v1/approvals/{id}/decide \
  -H "Content-Type: application/json" -d '{"approved": true}'

# Verify audit chain
curl http://localhost:8001/v1/audit/verify
```

## MCP Gateway

```bash
docker compose --profile gateway up -d
```

Add to your agent MCP config:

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

Tools: `request_action`, `check_approval`, `report_outcome`, `get_policy`, `evaluate_policy`

## Python SDK

### Session-scoped agent client (recommended for harnesses)

```python
from warden_sdk import WardenAgent, WardenBlocked, WardenDenied

async with WardenAgent("billing-bot") as agent:
    async with agent.trace():
        result = await agent.guarded(
            "payment.send",
            payload={"amount": 5000, "to": "vendor"},
            reasoning="Pay invoice INV-42",
            idempotency_key="inv-42",
            wait=True,   # block until human approves
        )
        await execute_payment(...)
        await agent.report(result.action_id, success=True, latency_ms=120)
```

Or register a callback and let the harness park:

```python
result = await agent.request(
    "payment.send",
    payload={"amount": 5000},
    callback_url="https://harness.example.com/warden/callback",
    callback_secret=os.environ["WARDEN_HMAC_SECRET"],
)
# result is Pending — store approval_id, exit the loop tick, resume on callback
```

### Decorator (simple case)

```python
from warden_sdk import guard

@guard(action="payment.send", wait=True)
async def send_payment(to: str, amount: float):
    ...
```

## Harness integrations

### MCP gateway (any MCP-compatible harness)

```bash
docker compose --profile gateway up -d
```

Tools exposed: `request_action`, `check_approval`, `report_outcome`, `batch_evaluate`, `get_policy`, `evaluate_policy`, `get_rate_limit`.

### OpenAI-compatible proxy (Hermes, custom harnesses)

```bash
docker compose --profile proxy up -d
```

Point the agent's OpenAI `base_url` at `http://localhost:9000`. Tool calls in chat completion responses are gated through Warden inline — blocked/pending calls become synthetic `warden.block` / `warden.require_approval` tool calls so the executor never runs them.

### Webhook callbacks

Decisions POST to `callback_url` with these headers:

```
X-Warden-Event: approval.decided
X-Warden-Timestamp: 2026-01-01T12:34:56Z
X-Warden-Signature: sha256=<hex>
```

Verify with `HMAC-SHA256(secret, timestamp + "." + body)`. Failed callbacks are retried with exponential backoff (up to 5 attempts) by the background worker.

## Repo structure

```
warden/
├── apps/
│   ├── core/       # FastAPI engine + orchestrator
│   ├── web/        # Next.js dashboard
│   ├── worker/     # Run queue consumer + scheduler
│   └── gateway/    # MCP gateway
├── packages/
│   ├── sdk-py/     # @guard + @task decorators
│   └── adapters/   # Hermes, OpenClaw, TrustAgent, etc.
├── docs/
│   └── specs/      # task-orchestration, memory governance
├── scripts/        # Demo scripts
└── docker-compose.yml
```

## Development

```bash
# Backend tests
make test

# Frontend dev (API must be running)
make web-dev

# Frontend production build
make web-build
```

## Slack notifications

Set `SLACK_WEBHOOK_URL` in `.env` to receive approval alerts.

## License

AGPL-3.0 — see [LICENSE](LICENSE).

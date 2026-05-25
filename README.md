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
| Control Tower | `/` | Stats, pending approvals, recent audit |
| Inbox | `/inbox` | Approve/deny gated actions |
| Fleet | `/agents` | Registered agent identities |
| Policies | `/policies` | View/edit rules, dry-run evaluator |
| Audit | `/audit` | Hash-chained ledger explorer |
| Kill Switch | `/killswitch` | Global halt + agent quarantine |
| Simulate | `/simulate` | Trigger test actions |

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

```python
from warden_sdk import guard

@guard(action="payment.send", wait=True)
async def send_payment(to: str, amount: float):
    ...
```

## Repo structure

```
warden/
├── apps/
│   ├── core/       # FastAPI engine
│   ├── web/        # Next.js dashboard
│   └── gateway/    # MCP gateway
├── packages/
│   ├── sdk-py/     # @guard decorator
│   └── adapters/   # Hermes, OpenClaw, etc.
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

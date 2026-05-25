# Warden — AI Agent Governance Skill

Install Warden governance for OpenClaw / MCP-compatible agents.

## Setup

1. Start Warden: `docker compose up -d` from the Warden repo
2. Add MCP server to your agent config:

```json
{
  "mcpServers": {
    "warden": {
      "command": "warden-gateway",
      "env": {
        "WARDEN_CORE_URL": "http://localhost:8000"
      }
    }
  }
}
```

3. Before consequential actions, call `request_action` tool
4. If `require_approval`, poll `check_approval` until decided
5. After execution, call `report_outcome`

## Policy defaults

- `payment.*` with amount > $100 → requires finance approval
- `db.delete` → blocked
- Everything else → log-only

## Dashboard

Open http://localhost:3000 for the approval inbox and audit explorer.

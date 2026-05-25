# Warden — AI Agent Governance Skill

Install Warden governance for OpenClaw / MCP-compatible agents.

## Setup

1. Start Warden: `make up` from the Warden repo (dashboard on :3001, API on :8001)
2. Add MCP server to your agent config:

```json
{
  "mcpServers": {
    "warden": {
      "command": "warden-gateway",
      "env": {
        "WARDEN_CORE_URL": "http://localhost:8001",
        "WARDEN_AGENT_ID": "550e8400-e29b-41d4-a716-446655440000"
      }
    }
  }
}
```

3. Before consequential actions, call `request_action`
4. If `require_approval`, poll `check_approval` until decided
5. After execution, call `report_outcome`

## Available MCP tools

**Governance:** `request_action`, `check_approval`, `report_outcome`, `batch_evaluate`, `get_policy`, `evaluate_policy`, `get_rate_limit`

**Memory:** `register_memory_context`, `check_memory_retrieval`, `propose_memory_write`

**Orchestrator:** `trigger_task`, `get_run`, `list_runs`, `complete_waitpoint`

## Policy defaults

- `payment.*` with amount > $100 → requires finance approval
- `db.delete` → blocked
- Everything else → log-only

## Dashboard

- **Inbox:** http://localhost:3001/inbox
- **Audit:** http://localhost:3001/audit
- **Runs:** http://localhost:3001/runs

## Docs

- [README](README.md)
- [Task orchestration](docs/specs/task-orchestration.md)
- [Memory governance](docs/specs/trustagent-memory-governance.md)

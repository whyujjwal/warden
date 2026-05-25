# Warden Adapters

Harness integration layer — same core engine, native control-flow hooks per framework.

| Adapter | Path | Status |
|---------|------|--------|
| MCP gateway (universal) | `apps/gateway/` | **Live** — `docker compose --profile gateway up -d` |
| OpenAI-compatible proxy | `apps/proxy/` | **Live** — `docker compose --profile proxy up -d` |
| TrustAgent research | `trustagent/README.md` | **Live** — benchmark + taxonomy mapping |
| Hermes plugin | `hermes_plugin/README.md` | Phase 2 |
| OpenClaw skill | `openclaw_skill/README.md` | Phase 2 |

## MCP gateway

Exposes Warden as MCP tools for any MCP-compatible agent harness. See [apps/gateway/warden_gateway/server.py](../apps/gateway/warden_gateway/server.py) for the full tool list.

## OpenAI proxy

Intercepts tool calls in chat completion responses and gates them through Warden before execution. Point the agent's OpenAI `base_url` at `http://localhost:9000`.

## Python SDK

For direct integration without MCP:

```bash
cd packages/sdk-py && pip install -e .
```

See [root README](../README.md#python-sdk).

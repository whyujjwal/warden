---
name: warden-governance
description: Governance adapter for Hermes — pre-action policy gate on ReAct loop
---

# Warden Hermes Plugin

Drop into `~/.hermes/plugins/warden.py` (Phase 2 — hook implementation).

Hooks the Action step before tool execution and routes through Warden policy gate.

See root `SKILL.md` for MCP gateway setup (works with Hermes today).

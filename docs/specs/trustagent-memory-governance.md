# TrustAgent-Inspired Memory Governance for Warden

> Warden is the **accountability layer** for agent memory — not a RAG engine.  
> Part of the [Warden Research Program](../research/README.md).

Inspired by [TrustAgent](https://github.com/Ymm-cll/TrustAgent) threat taxonomy (§2.2 Memory).

## Threat model → Warden controls

| TrustAgent threat | Warden control |
|---|---|
| Memory poisoning | Gate `memory.write` / `memory.assertion` via policy + approval |
| Privacy leakage | PII labels on context refs; block writes with `pii` + unverified |
| Short-term misuse | Session-scoped risk aggregation; turn-index tracking |

## Three layers (CoALA / TrustMem adapted)

```
Working Memory   → memory_context_refs (hash + labels, TTL, no raw transcript)
Episodic Memory  → actions + traces + audit_events (existing)
Semantic Memory  → memory_assertions (governed facts with trust_score)
```

## API surface

- `POST /v1/sessions` — create/resume agent session
- `GET /v1/sessions/{id}` — session detail + memory risk
- `POST /v1/memory/context/register` — register working-memory snapshot (hash only)
- `POST /v1/memory/retrieve/evaluate` — pre-check retrieval candidates
- `POST /v1/memory/writes/request` — gate long-term write
- `GET /v1/memory/assertions` — list governed facts
- `POST /v1/memory/assertions/{id}/verify` — cross-verify fact

## Policy actions

- `memory.write` — persist to long-term store
- `memory.retrieve` — use retrieved context in action
- `memory.assertion` — promote fact to semantic layer

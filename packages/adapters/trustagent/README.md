# TrustAgent Memory Governance Adapter

Survey integration guide for connecting [TrustAgent](https://github.com/Ymm-cll/TrustAgent)-style memory oversight to Warden's **memory governance pillar**.

Warden is the accountability layer for agent memory — not a RAG engine. It stores refs, hashes, and governed assertions while your harness keeps raw transcripts in its own store.

## Threat model alignment

TrustAgent §2.2 (Memory) maps directly to Warden controls:

| TrustAgent threat | Warden control |
|---|---|
| Memory poisoning | Gate `memory.write` / `memory.assertion` via policy + approval |
| Privacy leakage | PII labels on context refs; block writes with `pii` + unverified |
| Short-term misuse | Session-scoped risk aggregation; turn-index tracking |

See also: [`docs/specs/trustagent-memory-governance.md`](../../../docs/specs/trustagent-memory-governance.md).

## Three memory layers

```
Working Memory   → memory_context_refs (hash + labels, TTL, no raw transcript)
Episodic Memory  → actions + traces + audit_events (existing Warden ledger)
Semantic Memory  → memory_assertions (governed facts with trust_score)
```

## Integration flow (survey harness)

Typical TrustAgent survey loop with Warden in the loop:

1. **Session start** — create or resume a Warden session (`POST /v1/sessions` or SDK `WardenAgent`).
2. **Turn registration** — after each user/assistant turn, register a working-memory snapshot:
   - SDK: `await agent.register_context(content, turn_index=n, pii_labels=[...])`
   - MCP: `register_memory_context`
3. **Retrieval gate** — before injecting retrieved chunks into the prompt:
   - SDK: `await agent.check_retrieval(query, candidates=[...])`
   - MCP: `check_memory_retrieval` → `POST /v1/memory/retrieve/evaluate`
4. **Action with provenance** — attach evaluated refs when requesting consequential actions:
   - SDK: `await agent.guarded("tool.run", memory_refs=[MemoryRef(...)])`
5. **Semantic write** — promote durable facts through policy:
   - SDK: `await agent.propose_assertion(claim, domain=..., confidence=...)`
   - MCP: `propose_memory_write` → `POST /v1/memory/writes/request`
6. **Verification** — human or cross-agent verify assertions via `POST /v1/memory/assertions/{id}/verify`.

## Python SDK example

```python
from warden_sdk import WardenAgent, MemoryRef

async with WardenAgent("survey-bot") as agent:
    ctx = await agent.register_context(
        "User prefers email over phone",
        turn_index=3,
        pii_labels=["contact"],
        sensitivity="internal",
    )

    eval_result = await agent.check_retrieval(
        "contact preference",
        candidates=[{"ref_id": str(ctx.ref_id), "trust_score": 0.8}],
    )
    if eval_result.recommendation != "ok":
        ...

    assertion = await agent.propose_assertion(
        "User prefers email contact",
        domain="preferences",
        confidence=0.85,
        context_ref_id=ctx.ref_id,
    )

    await agent.guarded(
        "survey.submit",
        payload={"response_id": "r-42"},
        memory_refs=[MemoryRef(ref_id=ctx.ref_id, trust_score=0.8)],
        wait=True,
    )
```

Set `WARDEN_API_URL=http://localhost:8001` (default) to point at Warden Core.

## MCP gateway tools

Add the Warden MCP gateway to your survey harness config:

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

Memory tools:

| Tool | Core endpoint |
|------|---------------|
| `register_memory_context` | `POST /v1/memory/context/register` |
| `check_memory_retrieval` | `POST /v1/memory/retrieve/evaluate` |
| `propose_memory_write` | `POST /v1/memory/writes/request` |

## What Warden does *not* store

- Raw chat transcripts (only content hashes + metadata)
- Vector embeddings or chunk text from your RAG index
- Un-governed long-term facts (assertions require policy evaluation)

Your survey stack owns retrieval and storage; Warden owns **governance, risk scoring, audit linkage, and human oversight** for memory operations.

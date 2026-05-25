# Warden Architecture (Research View)

## Design principle

> **Governance overlay, not agent runtime.**  
> Agents keep their LLM, memory stores, and tools. Warden records, gates, and audits every consequential operation.

## Layered model

```mermaid
flowchart TB
    subgraph harness [Agent Harness]
        LLM[LLM Brain]
        WM[Working Memory local]
        TM[Tool Executor]
    end

    subgraph warden [Warden Control Plane]
        POL[Policy Engine]
        APP[Approval Service]
        MEM[Memory Governance]
        LED[Audit Ledger]
        EVA[Evaluation Framework]
    end

    subgraph store [Persistence]
        PG[(Postgres)]
        RD[(Redis)]
    end

    harness -->|SDK / MCP / Proxy| POL
    POL --> APP
    POL --> MEM
    POL --> LED
    EVA --> PG
    APP --> RD
    MEM --> PG
    LED --> PG
```

## TrustAgent module mapping

| TrustAgent module | Warden component | Storage |
|-------------------|------------------|---------|
| Brain (§2.1) | Policy on `reasoning`, trace risk | `actions.reasoning` |
| Memory long-term (§2.2) | Assertions, write gate | `memory_assertions` |
| Memory short-term (§2.2) | Context refs (hash only) | `memory_context_refs` |
| Tools (§2.3) | Action request, proxy gate | `actions`, audit |
| Agent↔Agent (§3) | Kill switch, quarantine | Redis |
| Agent↔User (§3) | Approvals, SSE inbox | `approval_requests` |
| Agent↔Env (§3) | Rate limits, env tags | Redis, `agents.environment` |

## Event taxonomy (audit ledger)

| Event type | TrustAgent link |
|------------|-----------------|
| `action.proposed` | Tool / env interaction |
| `policy.evaluated` | Defense decision |
| `approval.*` | Human-in-the-loop |
| `memory.context_registered` | Short-term memory oversight |
| `memory.write_requested` | Long-term write gate |
| `memory.assertion_*` | Semantic memory governance |
| `memory.retrieval_evaluated` | TrustRAG-style detection |
| `evaluation.run_completed` | Benchmark result |

## Research extensions

1. **Evaluation runs** — scripted scenarios with ground-truth labels
2. **Threat matrix API** — maps controls ↔ observed events
3. **Experiment reports** — exportable JSON for papers
4. **Consolidation** — episodic → semantic promotion with provenance

## Non-goals

- Vector DB / embedding pipeline (agents bring their own)
- Full RBAC / SSO (Phase 3)
- Replacing agent frameworks (OpenClaw, LangGraph, etc.)

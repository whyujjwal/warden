# Warden Research Program

> **Warden** is an open research platform for **TrustAgent-inspired agent governance** — implementing the threat taxonomy from [*A Survey on Trustworthy LLM Agents*](https://arxiv.org/abs/2503.09648) (Yu et al., 2025) as executable controls, not just literature review.

## Research question

Can a **modular control plane** (policy + approvals + audit + memory governance) measurably reduce agent trustworthiness failures across the TrustAgent intrinsic/extrinsic taxonomy?

## Position in the literature

| Survey | Object | Modular | Atk/Def/Eval | MAS |
|--------|--------|---------|--------------|-----|
| Liu et al. | LLM | ❌ | Atk/Eval | ❌ |
| TrustAgent (Yu et al.) | LLM + Agent | ✅ | Atk/Def/Eval | ✅ |
| **Warden (this project)** | Agent runtime | ✅ | **Implementation** | Partial |

Warden is **not** a replacement for benchmarks like Agent-SafetyBench or AgentDojo — it is the **governance substrate** those benchmarks can plug into.

## Document map

| Doc | Purpose |
|-----|---------|
| [Architecture](./architecture.md) | System design, data flows, module boundaries |
| [Threat taxonomy](./threat-taxonomy.md) | TrustAgent → Warden control mapping |
| [Memory governance](../specs/trustagent-memory-governance.md) | Memory layer spec (§2.2) |
| [Task orchestration](../specs/task-orchestration.md) | Task runs; orchestrator executes, Warden governs |
| [Benchmarks](./benchmarks.md) | Reproducible evaluation scenarios |
| [Roadmap](./roadmap.md) | Research milestones |

## Orchestrator

Warden adds **task orchestration with governance** — runs, schedules, event triggers, waits, and retries with policy/approval on every gated step.

| Doc | Purpose |
|-----|---------|
| [Task orchestration](../specs/task-orchestration.md) | `run_id` ↔ `action_id` linkage, approval-as-wait |

Implementation: `apps/core/warden/orchestrator/`, `apps/worker/`, dashboard `/tasks`, `/runs`, `/schedules`, `/queues`.

```bash
make demo-orchestrator
make worker
```

Dashboard: `/tasks` · `/runs` · `/schedules` · `/queues`

## Running experiments

```bash
make up
make demo-memory          # memory threat scenarios
make demo-orchestrator    # task orchestration demo
make benchmark-trustagent # full evaluation suite
curl http://localhost:8001/v1/research/taxonomy
curl http://localhost:8001/v1/evaluation/runs
```

Dashboard: `/threats`, `/research`, `/reports`, `/memory`, `/sessions`, `/runs`

## Intrinsic modules (TrustAgent §2)

```
Brain (LLM)     → Policy gate on reasoning + trace context
Memory          → Hash refs, assertions, retrieval evaluate
Tools           → Action request / batch evaluate / proxy gate
Orchestrator    → Task runs, schedules, waits (governance on each step)
```

## Extrinsic modules (TrustAgent §3)

```
Agent↔Agent     → parent_trace_id, fleet quarantine, kill switch
Agent↔User      → Approval inbox, webhook callbacks
Agent↔Env       → Environment tags, rate limits, audit ledger
```

## How to cite

```bibtex
@software{warden2025,
  title={Warden: TrustAgent-Inspired Control Plane for AI Agents},
  author={whyujjwal},
  year={2025},
  url={https://github.com/whyujjwal/warden}
}
```

Also cite TrustAgent survey: Yu et al., arXiv:2503.09648, 2025.

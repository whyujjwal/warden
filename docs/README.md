# Warden Documentation

## Research program

Start here: **[Research README](research/README.md)**

| Document | Description |
|----------|-------------|
| [Architecture](research/architecture.md) | System design, TrustAgent module mapping |
| [Threat taxonomy](research/threat-taxonomy.md) | Threats → Warden controls |
| [Benchmarks](research/benchmarks.md) | Evaluation scenarios (MEM-*, TOOL-*, BRAIN-*) |
| [Roadmap](research/roadmap.md) | Research milestones |

## Specifications

| Spec | Description |
|------|-------------|
| [Memory governance](specs/trustagent-memory-governance.md) | TrustAgent §2.2 implementation |
| [Task orchestration](specs/task-orchestration.md) | Orchestrator executes, Warden governs |

## Adapters

| Adapter | Path |
|---------|------|
| TrustAgent | `packages/adapters/trustagent/README.md` |
| Hermes / OpenClaw | `packages/adapters/README.md` |

## API quick reference

- Taxonomy: `GET /v1/research/taxonomy`
- Benchmark: `POST /v1/evaluation/runs`
- Report: `GET /v1/reports/experiment/latest`
- Memory: `POST /v1/memory/context/register`
- Actions (governance): `POST /v1/actions/request`
- Approvals SSE: `GET /v1/approvals/stream/events`
- Tasks: `POST /v1/tasks/{task_id}/trigger` · `GET /v1/runs/{run_id}`
- Events: `POST /v1/triggers/events`

Full API: http://localhost:8001/docs

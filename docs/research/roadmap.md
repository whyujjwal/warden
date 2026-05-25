# Research Roadmap

## Phase 1 — Foundation ✅

- [x] Policy engine + approvals + audit ledger
- [x] Trace/session correlation
- [x] Memory governance (context refs, assertions, retrieval evaluate)
- [x] TrustAgent memory spec + adapter README
- [x] Demo scripts (`demo`, `demo-memory`)

## Phase 2 — Research rigor (current)

- [x] Threat taxonomy API + dashboard
- [x] Evaluation run framework + benchmark script
- [x] Memory write approval flow
- [x] Assertion consolidation (supersede)
- [x] Experiment reports (JSON export)
- [x] Research documentation hub

## Phase 3 — Depth

- [ ] Brain module: multi-turn jailbreak detection (turn velocity, context hash drift)
- [ ] Tool module: MCP proxy mode for downstream servers
- [ ] Proxy streaming tool-call gating
- [ ] Policy persistence + version diff UI
- [ ] pgvector adapter for external semantic stores (governance metadata only)

## Phase 4 — Extrinsic / MAS

- [ ] Agent-to-agent prompt infection simulation
- [ ] Topology-aware quarantine (G-Safeguard inspired)
- [ ] BlockAgent-style consensus before cross-agent memory handoff
- [ ] MAS trace trees (`parent_trace_id` UI)

## Phase 5 — Publication artifacts

- [ ] Full Agent-SafetyBench adapter
- [ ] Reproducible Docker images + frozen policy snapshots
- [ ] Paper draft: "Warden: Executable TrustAgent Governance"

## Contributing experiments

1. Add scenario to `apps/core/warden/evaluation/scenarios.py`
2. Document in `benchmarks.md`
3. Run `make benchmark-trustagent`
4. Export report from `/reports`

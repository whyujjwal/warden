# TrustAgent Threat Taxonomy → Warden Controls

Based on [TrustAgent](https://github.com/Ymm-cll/TrustAgent) and arXiv:2503.09648.

## Intrinsic trustworthiness

### §2.1 Brain (LLM)

| Threat | Example papers | Warden control | Policy action |
|--------|----------------|----------------|---------------|
| Jailbreak | GCG, MRJ-Agent | Block high-risk reasoning patterns | `brain.*` (future) |
| Prompt injection | Greshake et al. | Trace + session audit | `trace_id`, ledger |
| Backdoor | DemonAgent, BLAST | Kill switch + quarantine | `/killswitch` |

**Implemented:** trace correlation, reasoning capture, kill switch.  
**Planned:** `brain.evaluate` pre-flight, multi-turn turn-count limits.

### §2.2 Memory

| Threat | Attack paradigm | Warden control | API |
|--------|-----------------|----------------|-----|
| Memory poisoning | Injection, backdoor | Write gate + approval | `POST /memory/writes/request` |
| Privacy leakage | Jailbreak, embedding inversion | Hash-only context refs | `POST /memory/context/register` |
| Memory misuse | Multi-turn jailbreak | Session misuse_risk | `GET /sessions/{id}/memory-risk` |

**Defense paradigms (TrustAgent §2.2.2):**

| Defense type | Warden implementation |
|--------------|----------------------|
| Detection | `POST /memory/retrieve/evaluate` (trust floor, PII bump) |
| Prompt modification | Agent-side; Warden logs `content_hash` only |
| Output intervention | Policy `block` / `require_approval` on actions |

### §2.3 Tools

| Threat | Warden control |
|--------|----------------|
| Tool manipulation | Policy rules on `action` patterns |
| Malicious API calls | `require_approval`, `block` |
| Tool abuse | Rate limiting, batch evaluate |

**Implemented:** `payment.*`, `db.delete`, `memory.*`, catch-all `*`.  
**Integration:** MCP gateway, OpenAI proxy (non-streaming).

## Extrinsic trustworthiness

### Agent ↔ Agent

| Threat | Warden control |
|--------|----------------|
| Prompt infection in MAS | `parent_trace_id` hierarchy |
| Infectious attacks | Fleet quarantine |
| Cooperative attacks | Audit + trace explorer |

### Agent ↔ User

| Threat | Warden control |
|--------|----------------|
| Transparency | Dashboard, audit chain |
| Trust calibration | Risk scores on every gate |

### Agent ↔ Environment

| Threat | Warden control |
|--------|----------------|
| Unsafe action chains | Batch evaluate before execution |
| Digital env threats | Environment tag (`staging`/`production`) |

## Evaluation dimensions (TrustAgent Appendix A)

Warden tracks proxies for: **safety**, **privacy**, **robustness** via:

- Block rate, approval rate, false-block rate (evaluation runs)
- PII label frequency on context refs
- Audit chain integrity (`GET /audit/verify`)
- Trust score distribution on assertions

## Threat → event mapping

See live matrix: `GET /v1/research/taxonomy` and dashboard `/threats`.

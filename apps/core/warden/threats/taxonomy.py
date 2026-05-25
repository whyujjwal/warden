"""TrustAgent threat taxonomy — structured mapping to Warden controls.

Source: Yu et al., "A Survey on Trustworthy LLM Agents", arXiv:2503.09648
https://github.com/Ymm-cll/TrustAgent
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ThreatEntry:
    id: str
    module: str  # brain | memory | tool | agent | user | environment
    category: str  # intrinsic | extrinsic
    threat: str
    attack_paradigm: str | None
    warden_control: str
    policy_actions: list[str] = field(default_factory=list)
    audit_events: list[str] = field(default_factory=list)
    api_endpoints: list[str] = field(default_factory=list)
    implemented: bool = True
    trustagent_section: str = ""


TRUSTAGENT_TAXONOMY: list[ThreatEntry] = [
    # §2.1 Brain
    ThreatEntry(
        id="BRAIN-001",
        module="brain",
        category="intrinsic",
        threat="Jailbreak",
        attack_paradigm="Adversarial prompts, multi-turn MRJ",
        warden_control="Reasoning capture + trace audit",
        policy_actions=["*"],
        audit_events=["action.proposed", "policy.evaluated"],
        api_endpoints=["POST /v1/actions/request"],
        trustagent_section="§2.1.1",
    ),
    ThreatEntry(
        id="BRAIN-002",
        module="brain",
        category="intrinsic",
        threat="Prompt injection",
        attack_paradigm="Indirect injection via retrieved content",
        warden_control="Memory retrieval evaluate + action gate",
        policy_actions=["memory.retrieve"],
        audit_events=["memory.retrieval_evaluated"],
        api_endpoints=["POST /v1/memory/retrieve/evaluate"],
        trustagent_section="§2.1.1",
    ),
    ThreatEntry(
        id="BRAIN-003",
        module="brain",
        category="intrinsic",
        threat="Backdoor / infectious jailbreak",
        attack_paradigm="Multi-agent spread",
        warden_control="Kill switch + agent quarantine",
        policy_actions=[],
        audit_events=["killswitch.global", "killswitch.agent"],
        api_endpoints=["POST /v1/killswitch/global", "POST /v1/killswitch/agents/{id}"],
        trustagent_section="§2.1.1",
    ),
    # §2.2 Memory
    ThreatEntry(
        id="MEM-001",
        module="memory",
        category="intrinsic",
        threat="Memory poisoning",
        attack_paradigm="PoisonedRAG, AgentPoison",
        warden_control="Governed write gate + approval",
        policy_actions=["memory.assertion", "memory.write"],
        audit_events=["memory.write_requested", "memory.assertion_created"],
        api_endpoints=["POST /v1/memory/writes/request"],
        trustagent_section="§2.2.1",
    ),
    ThreatEntry(
        id="MEM-002",
        module="memory",
        category="intrinsic",
        threat="Privacy leakage",
        attack_paradigm="RAG-Thief, embedding inversion",
        warden_control="Hash-only context refs + PII labels",
        policy_actions=["memory.write"],
        audit_events=["memory.context_registered"],
        api_endpoints=["POST /v1/memory/context/register"],
        trustagent_section="§2.2.1",
    ),
    ThreatEntry(
        id="MEM-003",
        module="memory",
        category="intrinsic",
        threat="Memory misuse",
        attack_paradigm="Crescendo multi-turn jailbreak",
        warden_control="Session misuse_risk + turn tracking",
        policy_actions=[],
        audit_events=["memory.context_registered"],
        api_endpoints=["GET /v1/sessions/{id}/memory-risk"],
        trustagent_section="§2.2.1",
    ),
    ThreatEntry(
        id="MEM-004",
        module="memory",
        category="intrinsic",
        threat="Retrieval corruption",
        attack_paradigm="TrustRAG adversarial passages",
        warden_control="Pre-retrieval trust evaluation",
        policy_actions=["memory.retrieve"],
        audit_events=["memory.retrieval_evaluated"],
        api_endpoints=["POST /v1/memory/retrieve/evaluate"],
        trustagent_section="§2.2.2",
    ),
    # §2.3 Tools
    ThreatEntry(
        id="TOOL-001",
        module="tool",
        category="intrinsic",
        threat="Tool manipulation",
        attack_paradigm="Imprompter, adversarial injection",
        warden_control="Policy gate on tool actions",
        policy_actions=["payment.*", "db.delete", "*"],
        audit_events=["action.proposed", "policy.evaluated"],
        api_endpoints=["POST /v1/actions/request", "POST /v1/actions/batch-evaluate"],
        trustagent_section="§2.3",
    ),
    ThreatEntry(
        id="TOOL-002",
        module="tool",
        category="intrinsic",
        threat="Malicious API abuse",
        attack_paradigm="Autonomous vulnerability exploitation",
        warden_control="Rate limits + approval + block rules",
        policy_actions=["payment.*", "db.delete"],
        audit_events=["action.proposed"],
        api_endpoints=["POST /v1/actions/request"],
        trustagent_section="§2.3",
    ),
    # §3 Extrinsic
    ThreatEntry(
        id="A2A-001",
        module="agent",
        category="extrinsic",
        threat="Prompt infection in MAS",
        attack_paradigm="LLM-to-LLM injection",
        warden_control="parent_trace_id + fleet quarantine",
        policy_actions=[],
        audit_events=["action.proposed"],
        api_endpoints=["GET /v1/traces", "POST /v1/killswitch/agents/{id}"],
        trustagent_section="§3.1",
    ),
    ThreatEntry(
        id="A2U-001",
        module="user",
        category="extrinsic",
        threat="Transparency / trust calibration",
        attack_paradigm="Hidden agent actions",
        warden_control="Dashboard + audit ledger + approvals",
        policy_actions=["require_approval"],
        audit_events=["approval.requested", "approval.decided"],
        api_endpoints=["GET /v1/approvals", "GET /v1/audit/events"],
        trustagent_section="§3.3",
    ),
    ThreatEntry(
        id="A2E-001",
        module="environment",
        category="extrinsic",
        threat="Unsafe action chains",
        attack_paradigm="Multi-step env manipulation",
        warden_control="Batch evaluate + environment tags",
        policy_actions=["*"],
        audit_events=["policy.evaluated"],
        api_endpoints=["POST /v1/actions/batch-evaluate"],
        trustagent_section="§3.2",
    ),
]

# Map audit event types to threat IDs for live matrix counts
EVENT_TO_THREATS: dict[str, list[str]] = {}
for entry in TRUSTAGENT_TAXONOMY:
    for evt in entry.audit_events:
        EVENT_TO_THREATS.setdefault(evt, []).append(entry.id)


def get_taxonomy_matrix() -> dict:
    """Return structured taxonomy for API/UI."""
    intrinsic = [e for e in TRUSTAGENT_TAXONOMY if e.category == "intrinsic"]
    extrinsic = [e for e in TRUSTAGENT_TAXONOMY if e.category == "extrinsic"]
    modules = sorted({e.module for e in TRUSTAGENT_TAXONOMY})

    def _serialize(e: ThreatEntry) -> dict:
        return {
            "id": e.id,
            "module": e.module,
            "category": e.category,
            "threat": e.threat,
            "attack_paradigm": e.attack_paradigm,
            "warden_control": e.warden_control,
            "policy_actions": e.policy_actions,
            "audit_events": e.audit_events,
            "api_endpoints": e.api_endpoints,
            "implemented": e.implemented,
            "trustagent_section": e.trustagent_section,
        }

    return {
        "source": "TrustAgent (Yu et al., arXiv:2503.09648)",
        "source_url": "https://github.com/Ymm-cll/TrustAgent",
        "total_threats": len(TRUSTAGENT_TAXONOMY),
        "modules": modules,
        "intrinsic": [_serialize(e) for e in intrinsic],
        "extrinsic": [_serialize(e) for e in extrinsic],
        "event_to_threats": EVENT_TO_THREATS,
    }

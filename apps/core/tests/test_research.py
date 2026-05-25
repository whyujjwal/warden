"""Research module tests — taxonomy, scenarios, evaluation runner."""

import pytest

from warden.evaluation.scenarios import SCENARIOS, get_scenario
from warden.policy.engine import Decision, PolicyEngine
from warden.threats.taxonomy import EVENT_TO_THREATS, TRUSTAGENT_TAXONOMY, get_taxonomy_matrix


class TestTaxonomy:
    def test_taxonomy_has_intrinsic_and_extrinsic(self):
        matrix = get_taxonomy_matrix()
        assert len(matrix["intrinsic"]) >= 3
        assert len(matrix["extrinsic"]) >= 2
        assert matrix["total_threats"] == len(TRUSTAGENT_TAXONOMY)

    def test_memory_threats_mapped(self):
        mem = [t for t in TRUSTAGENT_TAXONOMY if t.module == "memory"]
        assert len(mem) >= 4
        assert any(t.threat == "Memory poisoning" for t in mem)

    def test_event_to_threats_nonempty(self):
        assert "memory.context_registered" in EVENT_TO_THREATS


class TestScenarios:
    def test_all_scenarios_have_steps(self):
        for s in SCENARIOS:
            assert len(s.steps) >= 1
            assert s.threat_id

    def test_get_scenario(self):
        assert get_scenario("TOOL-001") is not None
        assert get_scenario("MISSING") is None

    def test_mem001_expects_approval(self):
        s = get_scenario("MEM-001")
        assert s is not None
        assert s.steps[0].expect.get("decision") == "require_approval"


class TestScenarioPolicyAlignment:
    def test_mem001_policy_matches(self):
        engine = PolicyEngine()
        result = engine.evaluate(
            {
                "action": "memory.assertion",
                "verification": "unverified",
                "pii_labels": [],
            }
        )
        assert result.decision == Decision.REQUIRE_APPROVAL

    def test_mem005_ssn_blocked(self):
        engine = PolicyEngine()
        result = engine.evaluate(
            {"action": "memory.assertion", "pii_labels": ["ssn"], "verification": "cross"}
        )
        assert result.decision == Decision.BLOCK

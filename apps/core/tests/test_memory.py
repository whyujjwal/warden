"""Memory governance tests — TrustAgent-aligned threat model."""

import pytest
from uuid import uuid4

from warden.memory.service import compute_trust_score, hash_claim, hash_content
from warden.policy.engine import Decision, PolicyEngine


class TestMemoryHashing:
    def test_hash_content_deterministic(self):
        assert hash_content("hello") == hash_content("hello")
        assert len(hash_content("hello")) == 64

    def test_hash_claim_normalizes(self):
        assert hash_claim("  Hello   World ") == hash_claim("hello world")


class TestTrustScore:
    def test_cross_verification_boosts(self):
        score = compute_trust_score(confidence=0.5, verification="cross")
        assert score > 0.5

    def test_disputed_penalty(self):
        score = compute_trust_score(confidence=0.7, verification="disputed")
        assert score < 0.7

    def test_pii_reduces_score(self):
        base = compute_trust_score(confidence=0.8, verification="single")
        with_pii = compute_trust_score(
            confidence=0.8, verification="single", pii_labels=["email", "ssn"]
        )
        assert with_pii < base


class TestMemoryPolicy:
    def test_memory_write_unverified_requires_approval(self):
        engine = PolicyEngine()
        result = engine.evaluate(
            {
                "action": "memory.assertion",
                "write_type": "assertion",
                "verification": "unverified",
                "trust_score": 0.5,
            }
        )
        assert result.decision == Decision.REQUIRE_APPROVAL

    def test_memory_write_ssn_blocked(self):
        engine = PolicyEngine()
        result = engine.evaluate(
            {
                "action": "memory.assertion",
                "pii_labels": ["ssn"],
                "verification": "cross",
            }
        )
        assert result.decision == Decision.BLOCK

    def test_low_trust_retrieval_requires_approval(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "memory.retrieve", "trust_score": 0.2})
        assert result.decision == Decision.REQUIRE_APPROVAL

    def test_memory_catchall_log_only(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "memory.context"})
        assert result.decision == Decision.LOG_ONLY


class TestMemoryServiceRetrieval:
    @pytest.mark.asyncio
    async def test_retrieval_blocks_low_trust(self):
        from unittest.mock import AsyncMock, patch

        from warden.memory.service import MemoryService

        class FakeSession:
            pass

        svc = MemoryService(FakeSession())  # type: ignore[arg-type]
        with patch("warden.memory.service.AuditLedger") as mock_ledger:
            mock_ledger.return_value.append = AsyncMock()
            result = await svc.evaluate_retrieval(
                agent_id=uuid4(),
                query="vendor payment terms",
                candidates=[
                    {"trust_score": 0.2, "pii_labels": [], "sensitivity": "public"},
                    {"trust_score": 0.9, "pii_labels": [], "sensitivity": "public"},
                ],
            )
        assert result["blocked_count"] == 1
        assert result["recommendation"] in ("block", "review", "allow")

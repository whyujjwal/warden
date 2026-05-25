import pytest
from datetime import UTC, datetime, timedelta

from warden.approvals.timeout import expires_at, parse_timeout
from warden.approvals.webhooks import sign
from warden.ledger.chain import GENESIS_HASH, compute_event_hash, verify_chain
from warden.policy.engine import Decision, PolicyEngine, PolicyRule, score_risk


class TestTimeout:
    def test_parse_minutes(self):
        assert parse_timeout("15m") == timedelta(minutes=15)

    def test_parse_hours(self):
        assert parse_timeout("1h") == timedelta(hours=1)

    def test_parse_seconds(self):
        assert parse_timeout("30s") == timedelta(seconds=30)

    def test_invalid_format(self):
        with pytest.raises(ValueError):
            parse_timeout("15 minutes")

    def test_expires_at(self):
        now = datetime(2026, 1, 1, tzinfo=UTC)
        result = expires_at("15m", now=now)
        assert result == now + timedelta(minutes=15)


class TestHashChain:
    def test_genesis_chain(self):
        payload = {"event": "system.init", "version": "0.1.0"}
        h = compute_event_hash(GENESIS_HASH, payload)
        assert len(h) == 64
        assert verify_chain([(GENESIS_HASH, h, payload)])

    def test_chained_events(self):
        p1 = {"event": "action.proposed", "action_id": "abc"}
        h1 = compute_event_hash(GENESIS_HASH, p1)
        p2 = {"event": "policy.evaluated", "decision": "allow"}
        h2 = compute_event_hash(h1, p2)
        assert verify_chain([(GENESIS_HASH, h1, p1), (h1, h2, p2)])

    def test_tamper_detection(self):
        payload = {"event": "action.proposed"}
        h = compute_event_hash(GENESIS_HASH, payload)
        tampered = {"event": "action.proposed", "decision": "allow"}
        assert not verify_chain([(GENESIS_HASH, h, tampered)])


class TestPolicyEngine:
    def test_payment_requires_approval(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "payment.send", "amount": 5000, "currency": "USD"})
        assert result.decision == Decision.REQUIRE_APPROVAL
        assert "role:finance" in result.approvers
        assert result.timeout == "15m"
        assert result.on_timeout == "deny"

    def test_small_payment_log_only(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "payment.send", "amount": 50})
        assert result.decision == Decision.LOG_ONLY

    def test_db_delete_blocked(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "db.delete", "table": "users"})
        assert result.decision == Decision.BLOCK

    def test_unknown_action_log_only_via_catchall(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "email.send", "audience": 10})
        assert result.decision == Decision.LOG_ONLY

    def test_evaluation_includes_timeout_metadata(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "payment.send", "amount": 200})
        assert result.timeout == "15m"
        assert result.on_timeout == "deny"


class TestRiskScoring:
    def test_high_amount_increases_risk(self):
        engine = PolicyEngine()
        small = engine.evaluate({"action": "payment.send", "amount": 200})
        large = engine.evaluate({"action": "payment.send", "amount": 50000})
        assert large.risk_score > small.risk_score
        assert 0.0 <= large.risk_score <= 1.0

    def test_block_decision_high_risk(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "db.delete", "table": "users"})
        assert result.risk_score >= 0.9

    def test_log_only_low_risk(self):
        engine = PolicyEngine()
        result = engine.evaluate({"action": "email.send"})
        assert result.risk_score <= 0.3

    def test_pii_bump(self):
        rule = PolicyRule(match={"action": "data.*"}, decision=Decision.LOG_ONLY)
        baseline = score_risk(rule, {"action": "data.read"})
        with_pii = score_risk(rule, {"action": "data.read", "data_sensitivity": "pii"})
        assert with_pii > baseline


class TestWebhookSignature:
    def test_signature_deterministic(self):
        sig1 = sign("secret", "2026-01-01T00:00:00Z", b'{"x":1}')
        sig2 = sign("secret", "2026-01-01T00:00:00Z", b'{"x":1}')
        assert sig1 == sig2
        assert sig1.startswith("sha256=")

    def test_signature_changes_with_body(self):
        sig1 = sign("secret", "2026-01-01T00:00:00Z", b'{"x":1}')
        sig2 = sign("secret", "2026-01-01T00:00:00Z", b'{"x":2}')
        assert sig1 != sig2

    def test_signature_changes_with_secret(self):
        sig1 = sign("a", "t", b"body")
        sig2 = sign("b", "t", b"body")
        assert sig1 != sig2

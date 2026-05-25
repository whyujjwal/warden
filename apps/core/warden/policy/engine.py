"""Declarative policy engine — compiled in-memory for sub-ms evaluation."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Decision(str, Enum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    BLOCK = "block"
    LOG_ONLY = "log_only"


@dataclass
class PolicyRule:
    match: dict[str, str]
    when: dict[str, Any] = field(default_factory=dict)
    decision: Decision = Decision.LOG_ONLY
    approvers: list[str] = field(default_factory=list)
    timeout: str | None = None
    on_timeout: str = "deny"
    risk_tier: str = "low"


@dataclass
class PolicyEvaluation:
    decision: Decision
    matched_rule_index: int | None
    approvers: list[str]
    policy_version: int
    reason: str
    timeout: str | None = None
    on_timeout: str = "deny"
    risk_tier: str = "low"
    risk_score: float = 0.0


DEFAULT_POLICY: list[PolicyRule] = [
    PolicyRule(
        match={"action": "memory.*"},
        when={"pii_labels_contains": "ssn"},
        decision=Decision.BLOCK,
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "memory.assertion"},
        when={"verification": "unverified"},
        decision=Decision.REQUIRE_APPROVAL,
        approvers=["role:security"],
        timeout="30m",
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "memory.write"},
        when={"verification": "unverified"},
        decision=Decision.REQUIRE_APPROVAL,
        approvers=["role:security"],
        timeout="30m",
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "memory.retrieve"},
        when={"trust_score_lt": 0.4},
        decision=Decision.REQUIRE_APPROVAL,
        approvers=["role:security"],
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "memory.*"},
        decision=Decision.LOG_ONLY,
        risk_tier="medium",
    ),
    PolicyRule(
        match={"action": "payment.*"},
        when={"amount_gt": 100},
        decision=Decision.REQUIRE_APPROVAL,
        approvers=["role:finance"],
        timeout="15m",
        on_timeout="deny",
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "db.delete"},
        decision=Decision.BLOCK,
        risk_tier="high",
    ),
    PolicyRule(
        match={"action": "*"},
        decision=Decision.LOG_ONLY,
        risk_tier="low",
    ),
]


def _matches_pattern(value: str, pattern: str) -> bool:
    if pattern == "*":
        return True
    if pattern.endswith(".*"):
        return value.startswith(pattern[:-2])
    return value == pattern


def _check_when(when: dict[str, Any], attributes: dict[str, Any]) -> bool:
    for key, expected in when.items():
        if key.endswith("_gt"):
            field_name = key[:-3]
            actual = attributes.get(field_name)
            if actual is None or not (float(actual) > float(expected)):
                return False
        elif key.endswith("_lt"):
            field_name = key[:-3]
            actual = attributes.get(field_name)
            if actual is None or not (float(actual) < float(expected)):
                return False
        elif key == "pii_labels_contains":
            labels = attributes.get("pii_labels") or []
            if expected not in labels:
                return False
        elif attributes.get(key) != expected:
            return False
    return True


class PolicyEngine:
    """First-match policy evaluator."""

    def __init__(self, rules: list[PolicyRule] | None = None, version: int = 1):
        self.rules = rules or DEFAULT_POLICY
        self.version = version

    def evaluate(self, attributes: dict[str, Any]) -> PolicyEvaluation:
        for idx, rule in enumerate(self.rules):
            match_ok = all(
                _matches_pattern(str(attributes.get(k, "")), v) for k, v in rule.match.items()
            )
            if not match_ok:
                continue
            if rule.when and not _check_when(rule.when, attributes):
                continue

            return PolicyEvaluation(
                decision=rule.decision,
                matched_rule_index=idx,
                approvers=rule.approvers,
                policy_version=self.version,
                reason=f"Matched rule {idx}: {rule.decision.value}",
                timeout=rule.timeout,
                on_timeout=rule.on_timeout,
                risk_tier=rule.risk_tier,
                risk_score=score_risk(rule, attributes),
            )

        return PolicyEvaluation(
            decision=Decision.BLOCK,
            matched_rule_index=None,
            approvers=[],
            policy_version=self.version,
            reason="No matching rule — default deny",
            timeout=None,
            on_timeout="deny",
            risk_tier="high",
            risk_score=1.0,
        )


_TIER_BASE = {"low": 0.1, "medium": 0.4, "high": 0.8}


def score_risk(rule: PolicyRule, attributes: dict[str, Any]) -> float:
    """Heuristic 0.0–1.0 risk score: tier base + decision + signals."""
    score = _TIER_BASE.get(rule.risk_tier, 0.3)
    if rule.decision == Decision.BLOCK:
        score = max(score, 0.95)
    elif rule.decision == Decision.REQUIRE_APPROVAL:
        score = max(score, 0.6)
    elif rule.decision == Decision.LOG_ONLY:
        score = min(score, 0.3)

    amount = attributes.get("amount")
    if isinstance(amount, (int, float)) and amount > 0:
        score += min(0.2, float(amount) / 50000.0)

    if attributes.get("data_sensitivity") == "pii":
        score += 0.15
    if str(attributes.get("action", "")).startswith("db."):
        score += 0.05

    pii_labels = attributes.get("pii_labels") or []
    if pii_labels:
        score += min(0.25, len(pii_labels) * 0.08)

    trust = attributes.get("trust_score")
    if isinstance(trust, (int, float)) and trust < 0.5:
        score += 0.2 * (1.0 - float(trust))

    if str(attributes.get("action", "")).startswith("memory."):
        score = max(score, 0.35)

    return round(min(1.0, max(0.0, score)), 3)

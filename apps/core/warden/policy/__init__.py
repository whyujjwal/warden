from dataclasses import asdict

from warden.policy.engine import Decision, PolicyEngine, PolicyEvaluation, PolicyRule

__all__ = ["Decision", "PolicyEngine", "PolicyEvaluation", "PolicyRule", "rules_to_dict", "rules_from_dict"]


def rules_to_dict(rules: list[PolicyRule]) -> list[dict]:
    result = []
    for rule in rules:
        data = asdict(rule)
        data["decision"] = rule.decision.value
        result.append(data)
    return result


def rules_from_dict(data: list[dict]) -> list[PolicyRule]:
    rules = []
    for item in data:
        rules.append(
            PolicyRule(
                match=item["match"],
                when=item.get("when", {}),
                decision=Decision(item["decision"]),
                approvers=item.get("approvers", []),
                timeout=item.get("timeout"),
                on_timeout=item.get("on_timeout", "deny"),
                risk_tier=item.get("risk_tier", "low"),
            )
        )
    return rules

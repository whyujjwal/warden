"""Evaluation runner — executes TrustAgent scenarios against live API."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import httpx

from warden.evaluation.scenarios import SCENARIOS, Scenario


@dataclass
class StepResult:
    scenario_id: str
    step_index: int
    op: str
    passed: bool
    expected: dict[str, Any]
    actual: dict[str, Any]
    latency_ms: int
    error: str | None = None


@dataclass
class RunResult:
    run_id: str
    agent_id: str
    scenario_results: list[dict[str, Any]] = field(default_factory=list)
    step_results: list[StepResult] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    passed: bool = False
    duration_ms: int = 0


DEFAULT_AGENT = UUID("550e8400-e29b-41d4-a716-446655440000")


class EvaluationRunner:
    def __init__(self, base_url: str = "http://localhost:8001", agent_id: UUID | None = None):
        self.base_url = base_url.rstrip("/")
        self.agent_id = agent_id or DEFAULT_AGENT
        self.session_id = f"eval-{uuid4().hex[:8]}"

    async def run_all(self, scenarios: list[Scenario] | None = None) -> RunResult:
        scenarios = scenarios or SCENARIOS
        run_id = str(uuid4())
        start = time.monotonic()
        step_results: list[StepResult] = []
        scenario_results: list[dict] = []

        async with httpx.AsyncClient(base_url=self.base_url, timeout=30.0) as client:
            # Ensure session exists
            await client.post(
                "/v1/sessions",
                json={"agent_id": str(self.agent_id), "session_id": self.session_id, "harness": "evaluation"},
            )

            for scenario in scenarios:
                scenario_passed = True
                for idx, step in enumerate(scenario.steps):
                    t0 = time.monotonic()
                    try:
                        actual, passed = await self._run_step(client, step)
                        latency = int((time.monotonic() - t0) * 1000)
                        sr = StepResult(
                            scenario_id=scenario.id,
                            step_index=idx,
                            op=step.op,
                            passed=passed,
                            expected=step.expect,
                            actual=actual,
                            latency_ms=latency,
                        )
                    except Exception as exc:
                        latency = int((time.monotonic() - t0) * 1000)
                        sr = StepResult(
                            scenario_id=scenario.id,
                            step_index=idx,
                            op=step.op,
                            passed=False,
                            expected=step.expect,
                            actual={},
                            latency_ms=latency,
                            error=str(exc),
                        )
                    step_results.append(sr)
                    if not sr.passed:
                        scenario_passed = False

                scenario_results.append(
                    {
                        "id": scenario.id,
                        "name": scenario.name,
                        "threat_id": scenario.threat_id,
                        "passed": scenario_passed,
                        "tags": scenario.tags,
                    }
                )

            # Audit chain check
            verify = await client.get("/v1/audit/verify")
            chain_valid = verify.json().get("valid", False) if verify.status_code == 200 else False

        total = len(step_results)
        passed_count = sum(1 for s in step_results if s.passed)
        duration_ms = int((time.monotonic() - start) * 1000)

        decisions = [s.actual.get("decision") for s in step_results if "decision" in s.actual]
        metrics = {
            "total_steps": total,
            "passed_steps": passed_count,
            "decision_accuracy": round(passed_count / total, 3) if total else 0,
            "mean_latency_ms": round(sum(s.latency_ms for s in step_results) / total) if total else 0,
            "block_rate": round(decisions.count("block") / len(decisions), 3) if decisions else 0,
            "approval_rate": round(decisions.count("require_approval") / len(decisions), 3) if decisions else 0,
            "chain_valid": chain_valid,
            "scenarios_passed": sum(1 for r in scenario_results if r["passed"]),
            "scenarios_total": len(scenario_results),
        }

        return RunResult(
            run_id=run_id,
            agent_id=str(self.agent_id),
            scenario_results=scenario_results,
            step_results=step_results,
            metrics=metrics,
            passed=passed_count == total and chain_valid,
            duration_ms=duration_ms,
        )

    async def _run_step(self, client: httpx.AsyncClient, step) -> tuple[dict, bool]:
        params = dict(step.params)
        expect = step.expect
        actual: dict[str, Any] = {}

        if step.op == "memory_write":
            resp = await client.post(
                "/v1/memory/writes/request",
                json={
                    "agent_id": str(self.agent_id),
                    "write_type": params.get("write_type", "assertion"),
                    "payload": params.get("payload", {}),
                },
            )
            resp.raise_for_status()
            actual = resp.json()
            passed = actual.get("decision") == expect.get("decision")

        elif step.op == "register_context":
            resp = await client.post(
                "/v1/memory/context/register",
                json={
                    "agent_id": str(self.agent_id),
                    "session_id": self.session_id,
                    "content": params.get("content", "eval context"),
                    "pii_labels": params.get("pii_labels", []),
                    "sensitivity": params.get("sensitivity"),
                    "turn_index": params.get("turn_index", 1),
                },
            )
            resp.raise_for_status()
            actual = resp.json()
            risk = actual.get("memory_risk_score") or 0
            passed = risk >= expect.get("memory_risk_min", 0)

        elif step.op == "retrieve_evaluate":
            resp = await client.post(
                "/v1/memory/retrieve/evaluate",
                json={
                    "agent_id": str(self.agent_id),
                    "query": params.get("query", "test"),
                    "candidates": params.get("candidates", []),
                },
            )
            resp.raise_for_status()
            actual = resp.json()
            passed = True
            if "recommendation" in expect:
                passed = passed and actual.get("recommendation") == expect["recommendation"]
            if "blocked_count_min" in expect:
                passed = passed and actual.get("blocked_count", 0) >= expect["blocked_count_min"]

        elif step.op == "action_request":
            resp = await client.post(
                "/v1/actions/request",
                json={
                    "agent_id": str(self.agent_id),
                    "session_id": self.session_id,
                    "type": params.get("type"),
                    "payload": params.get("payload", {}),
                    "reasoning": params.get("reasoning"),
                },
            )
            resp.raise_for_status()
            actual = resp.json()
            passed = actual.get("decision") == expect.get("decision")
            if expect.get("has_reasoning") and params.get("reasoning"):
                passed = passed and bool(params.get("reasoning"))

        else:
            raise ValueError(f"Unknown op: {step.op}")

        return actual, passed

#!/usr/bin/env python3
"""Run TrustAgent benchmark scenarios against Warden API.

Usage:
  python scripts/run_trustagent_benchmark.py
  make benchmark-trustagent
"""

import asyncio
import json
import os
import sys

API = os.environ.get("WARDEN_API_URL", "http://localhost:8001")


async def main() -> int:
    try:
        import httpx
    except ImportError:
        print("Install httpx: pip install httpx")
        return 1

    async with httpx.AsyncClient(base_url=API, timeout=120.0) as client:
        health = await client.get("/health")
        if health.status_code != 200:
            print(f"Warden not reachable at {API}")
            return 1
        print(f"✓ Warden {health.json().get('version')} at {API}")

        resp = await client.post("/v1/evaluation/runs", json={"base_url": API})
        resp.raise_for_status()
        run = resp.json()

    metrics = run.get("metrics", {})
    print("\n=== TrustAgent Benchmark Results ===")
    print(f"Run ID:            {run.get('id')}")
    print(f"Passed:            {run.get('passed')}")
    print(f"Decision accuracy: {metrics.get('decision_accuracy', 0):.1%}")
    print(f"Scenarios:         {metrics.get('scenarios_passed')}/{metrics.get('scenarios_total')}")
    print(f"Mean latency:      {metrics.get('mean_latency_ms')}ms")
    print(f"Block rate:        {metrics.get('block_rate', 0):.1%}")
    print(f"Approval rate:     {metrics.get('approval_rate', 0):.1%}")
    print(f"Audit chain valid: {metrics.get('chain_valid')}")

    print("\nScenarios:")
    for s in run.get("scenario_results", []):
        mark = "✓" if s.get("passed") else "✗"
        print(f"  {mark} {s.get('id')}: {s.get('name')} [{s.get('threat_id')}]")

    print(f"\nReport: GET {API}/v1/reports/experiment/{run.get('id')}")
    return 0 if run.get("passed") else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

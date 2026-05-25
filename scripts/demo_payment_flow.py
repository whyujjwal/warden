#!/usr/bin/env python3
"""
End-to-end demo: agent requests $5k payment → human approves → outcome logged.

Usage (with stack running via `make up`):
  python scripts/demo_payment_flow.py

In a second terminal, approve with:
  curl -X POST http://localhost:8000/v1/approvals/<approval_id>/decide \\
    -H "Content-Type: application/json" -d '{"approved": true}'
"""

import asyncio
import sys
from uuid import UUID, uuid4

import httpx

API = "http://localhost:8000"
AGENT_ID = UUID("550e8400-e29b-41d4-a716-446655440000")


async def main() -> None:
    async with httpx.AsyncClient(base_url=API, timeout=30.0) as client:
        # Health
        health = await client.get("/health")
        health.raise_for_status()
        print(f"✓ Warden {health.json()['version']} is up")

        # Request high-value payment
        resp = await client.post(
            "/v1/actions/request",
            json={
                "agent_id": str(AGENT_ID),
                "type": "payment.send",
                "payload": {"amount": 5000, "currency": "USD", "to": "vendor@acme.com"},
            },
        )
        resp.raise_for_status()
        data = resp.json()
        print(f"→ Policy decision: {data['decision']}")
        print(f"  Action ID:     {data['action_id']}")
        print(f"  Message:       {data['message']}")

        if data["decision"] != "require_approval":
            print("Expected require_approval — check policy rules")
            sys.exit(1)

        approval_id = data["approval_id"]
        print(f"  Approval ID:   {approval_id}")
        print()
        print("Waiting for human approval (poll every 2s)...")
        print(f"  Approve: curl -X POST {API}/v1/approvals/{approval_id}/decide \\")
        print('    -H "Content-Type: application/json" -d \'{"approved": true}\'')

        while True:
            check = await client.get(f"/v1/approvals/{approval_id}")
            check.raise_for_status()
            status = check.json()["status"]
            if status in ("approved", "edited"):
                print(f"\n✓ Approved ({status})")
                break
            if status in ("denied", "expired"):
                print(f"\n✗ {status}")
                sys.exit(1)
            await asyncio.sleep(2)

        # Report execution outcome
        outcome = await client.post(
            f"/v1/actions/{data['action_id']}/outcome",
            json={"success": True, "result": {"tx_id": str(uuid4())[:8]}},
        )
        outcome.raise_for_status()
        print("✓ Outcome recorded")

        # Verify audit chain
        verify = await client.get("/v1/audit/verify")
        verify.raise_for_status()
        v = verify.json()
        print(f"✓ Audit chain valid ({v['event_count']} events)")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.ConnectError:
        print("Cannot connect to Warden API. Start the stack: make up")
        sys.exit(1)

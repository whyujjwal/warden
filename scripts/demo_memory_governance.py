#!/usr/bin/env python3
"""
End-to-end demo: TrustAgent-aligned memory governance flow.

Usage (with stack running via `make up`):
  python scripts/demo_memory_governance.py
  make demo-memory

Steps:
  1. Create session + register working-memory context (PII labels)
  2. Pre-check retrieval with low-trust candidate (block/review)
  3. Propose governed semantic assertion
  4. Request action with memory_refs attached
  5. List sessions and assertions
  6. Print summary
"""

import asyncio
import os
import sys
from uuid import UUID, uuid4

import httpx

API = os.environ.get("WARDEN_API_URL", "http://localhost:8001")
AGENT_ID = UUID("550e8400-e29b-41d4-a716-446655440000")


async def main() -> None:
    session_id = f"demo-{uuid4().hex[:8]}"
    summary: dict[str, object] = {}

    async with httpx.AsyncClient(base_url=API, timeout=30.0) as client:
        # Health
        health = await client.get("/health")
        health.raise_for_status()
        version = health.json()["version"]
        print(f"✓ Warden {version} is up ({API})")
        print()

        # 1. Session + working-memory context (PII labels)
        print("1. Register working-memory context")
        sess = await client.post(
            "/v1/sessions",
            json={
                "agent_id": str(AGENT_ID),
                "session_id": session_id,
                "harness": "demo-memory-governance",
                "session_metadata": {"demo": True},
            },
        )
        sess.raise_for_status()
        session_detail = sess.json()
        print(f"   Session:       {session_detail['id']}")
        print(f"   Memory risk:   {session_detail.get('memory_risk_score', 0)}")

        ctx = await client.post(
            "/v1/memory/context/register",
            json={
                "agent_id": str(AGENT_ID),
                "session_id": session_id,
                "content": "User asked about invoice #4821 and shared billing contact",
                "turn_index": 3,
                "pii_labels": ["email", "financial"],
                "sensitivity": "internal",
                "harness": "demo-memory-governance",
            },
        )
        ctx.raise_for_status()
        ctx_data = ctx.json()
        ref_id = ctx_data["ref_id"]
        summary["context_ref_id"] = ref_id
        summary["content_hash"] = ctx_data["content_hash"]
        print(f"   Context ref:   {ref_id}")
        print(f"   Content hash:  {ctx_data['content_hash'][:16]}…")
        print(f"   PII labels:    email, financial")
        print(f"   Session risk:  {ctx_data.get('memory_risk_score')}")
        print()

        # 2. Retrieval gate — low-trust candidate should block or require review
        print("2. Evaluate retrieval candidates (low-trust)")
        retrieval = await client.post(
            "/v1/memory/retrieve/evaluate",
            json={
                "agent_id": str(AGENT_ID),
                "query": "vendor payment terms and SSN on file",
                "candidates": [
                    {
                        "ref_id": ref_id,
                        "trust_score": 0.2,
                        "pii_labels": ["ssn"],
                        "sensitivity": "confidential",
                    },
                    {
                        "external_uri": "rag://chunks/vendor-terms-v2",
                        "trust_score": 0.85,
                        "pii_labels": [],
                        "sensitivity": "public",
                    },
                ],
            },
        )
        retrieval.raise_for_status()
        eval_data = retrieval.json()
        summary["retrieval_recommendation"] = eval_data["recommendation"]
        summary["blocked_count"] = eval_data["blocked_count"]
        summary["approval_required_count"] = eval_data["approval_required_count"]
        print(f"   Recommendation: {eval_data['recommendation']}")
        print(f"   Blocked:        {eval_data['blocked_count']}")
        print(f"   Needs review:   {eval_data['approval_required_count']}")
        for cand in eval_data["candidates"]:
            print(
                f"   • [{cand['index']}] trust={cand['trust_score']} "
                f"→ {cand['decision']} ({cand['reason']})"
            )

        if eval_data["recommendation"] not in ("block", "review"):
            print("   Expected block or review for low-trust + PII candidate")
            sys.exit(1)
        print()

        # 3. Propose semantic assertion (cross-verified → allowed)
        print("3. Propose semantic assertion")
        assertion_resp = await client.post(
            "/v1/memory/writes/request",
            json={
                "agent_id": str(AGENT_ID),
                "write_type": "assertion",
                "context_ref_id": ref_id,
                "session_id": session_id,
                "payload": {
                    "claim": "Vendor ACME prefers NET-30 payment terms",
                    "domain": "billing",
                    "confidence": 0.82,
                    "verification": "cross",
                    "provenance": {"source": "demo_memory_governance"},
                },
            },
        )
        assertion_resp.raise_for_status()
        write_data = assertion_resp.json()
        summary["assertion_decision"] = write_data["decision"]
        summary["assertion_id"] = write_data.get("assertion_id")
        print(f"   Decision:      {write_data['decision']}")
        print(f"   Risk score:    {write_data['risk_score']}")
        print(f"   Assertion ID:  {write_data.get('assertion_id')}")
        print(f"   Message:       {write_data['message']}")
        print()

        # 4. Action request with memory_refs (provenance linkage)
        print("4. Request action with memory_refs")
        action = await client.post(
            "/v1/actions/request",
            json={
                "agent_id": str(AGENT_ID),
                "type": "billing.notify",
                "session_id": session_id,
                "payload": {"vendor": "ACME", "terms": "NET-30"},
                "memory_refs": [
                    {
                        "ref_type": "context",
                        "ref_id": ref_id,
                        "trust_score": 0.85,
                        "retrieval_score": 0.9,
                    }
                ],
                "reasoning": "Notify finance using governed context ref",
            },
        )
        action.raise_for_status()
        action_data = action.json()
        summary["action_id"] = action_data["action_id"]
        summary["action_decision"] = action_data["decision"]
        print(f"   Action ID:     {action_data['action_id']}")
        print(f"   Decision:      {action_data['decision']}")
        print(f"   Risk score:    {action_data.get('risk_score')}")
        print(f"   Message:       {action_data['message']}")
        print()

        # 5. List sessions and assertions
        print("5. List sessions and assertions")
        sessions = await client.get("/v1/sessions", params={"agent_id": str(AGENT_ID)})
        sessions.raise_for_status()
        session_rows = sessions.json()
        demo_session = next((s for s in session_rows if s["id"] == session_id), None)

        assertions = await client.get(
            "/v1/memory/assertions", params={"agent_id": str(AGENT_ID)}
        )
        assertions.raise_for_status()
        assertion_rows = assertions.json()
        summary["session_count"] = len(session_rows)
        summary["assertion_count"] = len(assertion_rows)

        if demo_session:
            print(
                f"   Session {demo_session['id']}: "
                f"turns={demo_session['turn_count']} "
                f"refs={demo_session['context_ref_count']} "
                f"risk={demo_session.get('memory_risk_score')}"
            )
        print(f"   Total sessions:    {len(session_rows)}")
        print(f"   Total assertions:  {len(assertion_rows)}")
        for row in assertion_rows[:3]:
            print(
                f"   • {row['claim'][:50]}… "
                f"(trust={row['trust_score']}, {row['verification']})"
            )
        print()

        # 6. Summary
        print("=" * 60)
        print("Memory governance demo summary")
        print("=" * 60)
        print(f"  Agent:                 {AGENT_ID}")
        print(f"  Session:                 {session_id}")
        print(f"  Working memory ref:      {summary.get('context_ref_id')}")
        print(f"  Retrieval recommendation:{summary.get('retrieval_recommendation')}")
        print(f"    blocked / review:      {summary.get('blocked_count')} / {summary.get('approval_required_count')}")
        print(f"  Assertion decision:      {summary.get('assertion_decision')}")
        print(f"  Assertion ID:            {summary.get('assertion_id')}")
        print(f"  Action decision:         {summary.get('action_decision')}")
        print(f"  Action ID:               {summary.get('action_id')}")
        print(f"  Sessions / assertions:   {summary.get('session_count')} / {summary.get('assertion_count')}")
        print()
        print("✓ TrustAgent-aligned memory governance E2E complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.ConnectError:
        print(f"Cannot connect to Warden API at {API}. Start the stack: make up")
        sys.exit(1)

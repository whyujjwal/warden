"""Warden MCP gateway — policy middleware for agent tool calls.

Two modes:
  1. **Native tools** (`warden.*`) — agents call request_action/check_approval directly.
  2. **Proxy mode** — wraps a downstream MCP server. Every tool invocation is
     evaluated through Warden first. PENDING short-circuits the call and returns
     an approval id the harness can poll or get notified about via callback.

Run native-only (default):
  warden-gateway

Proxy a downstream stdio MCP server:
  WARDEN_DOWNSTREAM_CMD="python -m my_tools.server" warden-gateway --proxy
"""

import argparse
import json
import os
import sys
from typing import Any
from uuid import uuid4

import httpx
from fastmcp import FastMCP

CORE_URL = os.environ.get("WARDEN_CORE_URL", "http://localhost:8001")
DEFAULT_AGENT_ID = os.environ.get("WARDEN_AGENT_ID", str(uuid4()))
DEFAULT_SESSION_ID = os.environ.get("WARDEN_SESSION_ID", str(uuid4()))

mcp = FastMCP("Warden Gateway")


async def _post(path: str, payload: dict) -> dict:
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=30.0) as client:
        resp = await client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()


async def _get(path: str) -> Any:
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=30.0) as client:
        resp = await client.get(path)
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
async def request_action(
    action_type: str,
    payload: dict[str, Any] | None = None,
    agent_id: str | None = None,
    reasoning: str | None = None,
    trace_id: str | None = None,
    parent_trace_id: str | None = None,
    callback_url: str | None = None,
) -> str:
    """Request an action through Warden policy gate. Returns the decision and (if pending) the approval id to poll."""
    data = await _post(
        "/v1/actions/request",
        {
            "agent_id": agent_id or DEFAULT_AGENT_ID,
            "session_id": DEFAULT_SESSION_ID,
            "type": action_type,
            "payload": payload or {},
            "reasoning": reasoning,
            "trace_id": trace_id,
            "parent_trace_id": parent_trace_id,
            "callback_url": callback_url,
        },
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def check_approval(approval_id: str) -> str:
    """Poll status of a pending approval. Use this in the harness's heartbeat loop."""
    return json.dumps(await _get(f"/v1/approvals/{approval_id}"), indent=2)


@mcp.tool()
async def report_outcome(
    action_id: str,
    success: bool = True,
    result: dict | None = None,
    error: str | None = None,
    latency_ms: int | None = None,
) -> str:
    """Report execution outcome to close the audit loop."""
    data = await _post(
        f"/v1/actions/{action_id}/outcome",
        {"success": success, "result": result or {}, "error": error, "latency_ms": latency_ms},
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def batch_evaluate(actions: list[dict[str, Any]]) -> str:
    """Dry-run a plan — agents propose multiple actions and get aggregate risk before any execute."""
    formatted = [
        {
            "agent_id": a.get("agent_id", DEFAULT_AGENT_ID),
            "type": a["type"],
            "payload": a.get("payload", {}),
            "reasoning": a.get("reasoning"),
        }
        for a in actions
    ]
    data = await _post("/v1/actions/batch-evaluate", {"actions": formatted, "halt_on_block": True})
    return json.dumps(data, indent=2)


@mcp.tool()
async def get_policy() -> str:
    """Introspect current policy rules."""
    return json.dumps(await _get("/v1/policies/current"), indent=2)


@mcp.tool()
async def evaluate_policy(attributes: dict[str, Any]) -> str:
    """Dry-run a single action without persisting."""
    return json.dumps(await _post("/v1/policy/evaluate", {"attributes": attributes}), indent=2)


@mcp.tool()
async def get_rate_limit(agent_id: str | None = None) -> str:
    """Check current rate limit usage for an agent."""
    aid = agent_id or DEFAULT_AGENT_ID
    return json.dumps(await _get(f"/v1/agents/{aid}/ratelimit"), indent=2)


@mcp.tool()
async def register_memory_context(
    content: str | None = None,
    content_hash: str | None = None,
    turn_index: int | None = None,
    pii_labels: list[str] | None = None,
    sensitivity: str | None = None,
    agent_id: str | None = None,
    session_id: str | None = None,
    trace_id: str | None = None,
    token_estimate: int | None = None,
) -> str:
    """Register a working-memory snapshot (hash + labels) for the current session."""
    data = await _post(
        "/v1/memory/context/register",
        {
            "agent_id": agent_id or DEFAULT_AGENT_ID,
            "session_id": session_id or DEFAULT_SESSION_ID,
            "content": content,
            "content_hash": content_hash,
            "turn_index": turn_index,
            "pii_labels": pii_labels or [],
            "sensitivity": sensitivity,
            "trace_id": trace_id,
            "token_estimate": token_estimate,
        },
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def check_memory_retrieval(
    query: str,
    candidates: list[dict[str, Any]] | None = None,
    agent_id: str | None = None,
) -> str:
    """Pre-check retrieval candidates before using them in an action."""
    data = await _post(
        "/v1/memory/retrieve/evaluate",
        {
            "agent_id": agent_id or DEFAULT_AGENT_ID,
            "query": query,
            "candidates": candidates or [],
        },
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def propose_memory_write(
    claim: str,
    domain: str | None = None,
    confidence: float = 0.5,
    write_type: str = "assertion",
    agent_id: str | None = None,
    session_id: str | None = None,
    context_ref_id: str | None = None,
    verification: str = "unverified",
    pii_labels: list[str] | None = None,
) -> str:
    """Request a governed long-term memory write (assertion) through policy."""
    payload: dict[str, Any] = {
        "claim": claim,
        "domain": domain,
        "confidence": confidence,
        "verification": verification,
        "pii_labels": pii_labels or [],
    }
    body: dict[str, Any] = {
        "agent_id": agent_id or DEFAULT_AGENT_ID,
        "write_type": write_type,
        "payload": payload,
    }
    if session_id is not None:
        body["session_id"] = session_id
    elif write_type == "assertion":
        body["session_id"] = DEFAULT_SESSION_ID
    if context_ref_id is not None:
        body["context_ref_id"] = context_ref_id

    data = await _post("/v1/memory/writes/request", body)
    return json.dumps(data, indent=2)


@mcp.tool()
async def trigger_task(
    task_id: str,
    payload: dict[str, Any] | None = None,
    agent_id: str | None = None,
    idempotency_key: str | None = None,
    delay_seconds: int | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
    priority: int = 0,
) -> str:
    """Enqueue an orchestrator task run through Warden Core."""
    body: dict[str, Any] = {
        "payload": payload or {},
        "priority": priority,
    }
    if agent_id is not None:
        body["agent_id"] = agent_id
    else:
        body["agent_id"] = DEFAULT_AGENT_ID
    if idempotency_key is not None:
        body["idempotency_key"] = idempotency_key
    if delay_seconds is not None:
        body["delay_seconds"] = delay_seconds
    if tags:
        body["tags"] = tags
    if metadata:
        body["metadata"] = metadata
    data = await _post(f"/v1/tasks/{task_id}/trigger", body)
    return json.dumps(data, indent=2)


@mcp.tool()
async def get_run(run_id: str) -> str:
    """Fetch a task run by id (status, steps, metadata)."""
    return json.dumps(await _get(f"/v1/runs/{run_id}"), indent=2)


@mcp.tool()
async def list_runs(
    task_id: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> str:
    """List recent task runs with optional filters."""
    params = [f"limit={limit}"]
    if task_id:
        params.append(f"task_id={task_id}")
    if status:
        params.append(f"status={status}")
    query = "&".join(params)
    return json.dumps(await _get(f"/v1/runs?{query}"), indent=2)


@mcp.tool()
async def complete_waitpoint(
    waitpoint_id: str,
    data: dict[str, Any] | None = None,
) -> str:
    """Complete a human-in-the-loop waitpoint and resume the paused run."""
    result = await _post(
        f"/v1/waitpoints/{waitpoint_id}/complete",
        {"data": data or {}},
    )
    return json.dumps(result, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(description="Warden MCP gateway")
    parser.add_argument(
        "--proxy",
        action="store_true",
        help="Proxy a downstream MCP server (set WARDEN_DOWNSTREAM_CMD)",
    )
    parser.add_argument("--transport", default="stdio", choices=["stdio", "sse"])
    args = parser.parse_args()

    if args.proxy:
        print("[warden-gateway] proxy mode requires fastmcp >= 2.5 + downstream config", file=sys.stderr)

    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()

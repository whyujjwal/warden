"""Warden MCP gateway — exposes Warden tools and proxies policy-gated actions."""

import json
import os
from typing import Any
from uuid import UUID, uuid4

import httpx
from fastmcp import FastMCP

CORE_URL = os.environ.get("WARDEN_CORE_URL", "http://localhost:8000")
DEFAULT_AGENT_ID = os.environ.get("WARDEN_AGENT_ID", str(uuid4()))

mcp = FastMCP("Warden Gateway")


async def _post(path: str, payload: dict) -> dict:
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=30.0) as client:
        resp = await client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()


async def _get(path: str) -> dict | list:
    async with httpx.AsyncClient(base_url=CORE_URL, timeout=30.0) as client:
        resp = await client.get(path)
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
async def request_action(
    action_type: str,
    payload: dict[str, Any] | None = None,
    agent_id: str | None = None,
) -> str:
    """Request an action through Warden policy gate. Returns ALLOWED, DENIED, or PENDING."""
    data = await _post(
        "/v1/actions/request",
        {
            "agent_id": agent_id or DEFAULT_AGENT_ID,
            "type": action_type,
            "payload": payload or {},
        },
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def check_approval(approval_id: str) -> str:
    """Check status of a pending approval request."""
    data = await _get(f"/v1/approvals/{approval_id}")
    return json.dumps(data, indent=2)


@mcp.tool()
async def report_outcome(action_id: str, success: bool = True, result: dict | None = None) -> str:
    """Report execution outcome for an action."""
    data = await _post(
        f"/v1/actions/{action_id}/outcome",
        {"success": success, "result": result or {}},
    )
    return json.dumps(data, indent=2)


@mcp.tool()
async def get_policy() -> str:
    """Introspect current policy rules."""
    data = await _get("/v1/policies/current")
    return json.dumps(data, indent=2)


@mcp.tool()
async def evaluate_policy(attributes: dict[str, Any]) -> str:
    """Dry-run policy evaluation without persisting."""
    data = await _post("/v1/policy/evaluate", {"attributes": attributes})
    return json.dumps(data, indent=2)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()

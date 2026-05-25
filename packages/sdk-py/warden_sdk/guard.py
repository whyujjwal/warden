"""@warden.guard decorator — gates consequential functions through Warden policy."""

import asyncio
import functools
import os
from typing import Any, Callable
from uuid import UUID, uuid4

import httpx

WARDEN_API_URL = os.environ.get("WARDEN_API_URL", "http://localhost:8001")


class WardenBlocked(Exception):
    pass


class WardenDenied(Exception):
    pass


class WardenExpired(Exception):
    pass


class WardenPendingApproval(Exception):
    def __init__(self, approval_id: UUID, action_id: UUID):
        self.approval_id = approval_id
        self.action_id = action_id
        super().__init__(f"Approval pending: {approval_id}")


async def check_approval(
    approval_id: UUID,
    *,
    api_url: str | None = None,
) -> dict:
    base_url = api_url or WARDEN_API_URL
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{base_url}/v1/approvals/{approval_id}", timeout=10.0)
        resp.raise_for_status()
        return resp.json()


async def wait_for_approval(
    approval_id: UUID,
    *,
    api_url: str | None = None,
    poll_interval: float = 2.0,
    timeout: float = 900.0,
) -> dict:
    """Poll until approval is decided, denied, or expired."""
    deadline = asyncio.get_event_loop().time() + timeout
    terminal = {"approved", "denied", "edited", "expired"}

    while asyncio.get_event_loop().time() < deadline:
        data = await check_approval(approval_id, api_url=api_url)
        status = data["status"]
        if status in terminal:
            return data
        await asyncio.sleep(poll_interval)

    raise TimeoutError(f"Approval {approval_id} not decided within {timeout}s")


async def report_outcome(
    action_id: UUID,
    *,
    result: dict | None = None,
    success: bool = True,
    error: str | None = None,
    api_url: str | None = None,
) -> None:
    base_url = api_url or WARDEN_API_URL
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{base_url}/v1/actions/{action_id}/outcome",
            json={"result": result or {}, "success": success, "error": error},
            timeout=10.0,
        )
        resp.raise_for_status()


def guard(
    action: str,
    *,
    agent_id: UUID | None = None,
    api_url: str | None = None,
    wait: bool = False,
    poll_interval: float = 2.0,
) -> Callable:
    """
    Decorator that evaluates an action against Warden policy before execution.

    Example:
        @warden.guard(action="payment.send", wait=True)
        async def send_payment(to: str, amount: float): ...
    """

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
            resolved_agent = agent_id or uuid4()
            base_url = api_url or WARDEN_API_URL

            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{base_url}/v1/actions/request",
                    json={
                        "agent_id": str(resolved_agent),
                        "type": action,
                        "payload": kwargs,
                    },
                    timeout=10.0,
                )
                resp.raise_for_status()
                data = resp.json()

            decision = data["decision"]
            action_id = UUID(data["action_id"])

            if decision == "block":
                raise WardenBlocked(data.get("message", "Action blocked by policy"))

            if decision == "require_approval":
                approval_id = UUID(data["approval_id"])
                if not wait:
                    raise WardenPendingApproval(approval_id, action_id)

                approval = await wait_for_approval(
                    approval_id,
                    api_url=base_url,
                    poll_interval=poll_interval,
                )
                status = approval["status"]
                if status == "denied":
                    raise WardenDenied("Action denied by approver")
                if status == "expired":
                    raise WardenExpired("Approval request expired")

            try:
                result = await fn(*args, **kwargs)
            except Exception as exc:
                await report_outcome(
                    action_id,
                    success=False,
                    error=str(exc),
                    api_url=base_url,
                )
                raise

            await report_outcome(
                action_id,
                result={"value": str(result)} if result is not None else {},
                success=True,
                api_url=base_url,
            )
            return result

        @functools.wraps(fn)
        def sync_wrapper(*args: Any, **kwargs: Any) -> Any:
            raise NotImplementedError("Use async functions with @warden.guard for now")

        if asyncio.iscoroutinefunction(fn):
            return async_wrapper
        return sync_wrapper

    return decorator

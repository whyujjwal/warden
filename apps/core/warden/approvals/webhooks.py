"""HMAC-signed callback dispatch — harnesses subscribe to approval decisions."""

import asyncio
import hashlib
import hmac
import json
from datetime import UTC, datetime
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import ApprovalRequest

CALLBACK_HEADER = "X-Warden-Signature"
CALLBACK_TIMESTAMP = "X-Warden-Timestamp"
CALLBACK_EVENT = "X-Warden-Event"
MAX_ATTEMPTS = 5


def sign(secret: str, timestamp: str, body: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), digestmod=hashlib.sha256)
    mac.update(timestamp.encode("utf-8"))
    mac.update(b".")
    mac.update(body)
    return f"sha256={mac.hexdigest()}"


async def dispatch_decision(
    *,
    approval: ApprovalRequest,
    action_id: UUID,
    event: str,
) -> None:
    """Fire-and-forget callback. Caller commits the session for status updates."""
    if not approval.callback_url:
        return

    payload = {
        "event": event,
        "approval_id": str(approval.id),
        "action_id": str(action_id),
        "status": approval.status.value if approval.status else None,
        "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
        "edited_payload": approval.edited_payload,
    }
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    timestamp = datetime.now(UTC).isoformat()

    headers = {
        "Content-Type": "application/json",
        CALLBACK_TIMESTAMP: timestamp,
        CALLBACK_EVENT: event,
    }
    if approval.callback_secret:
        headers[CALLBACK_HEADER] = sign(approval.callback_secret, timestamp, body)

    last_status = "failed"
    async with httpx.AsyncClient(timeout=10.0) as client:
        for attempt in range(MAX_ATTEMPTS):
            try:
                resp = await client.post(approval.callback_url, content=body, headers=headers)
                if 200 <= resp.status_code < 300:
                    last_status = f"delivered:{resp.status_code}"
                    break
                last_status = f"http_{resp.status_code}"
            except Exception as exc:
                last_status = f"error:{type(exc).__name__}"
            await asyncio.sleep(min(2**attempt, 8))
            approval.callback_attempts += 1

    approval.callback_status = last_status
    approval.callback_attempts += 1


async def replay_failed_callbacks(session: AsyncSession, *, limit: int = 50) -> int:
    """Retry callbacks that failed after a decision was already made."""
    result = await session.execute(
        select(ApprovalRequest)
        .where(
            ApprovalRequest.callback_url.is_not(None),
            ApprovalRequest.callback_status.like("error%")
            | ApprovalRequest.callback_status.like("http_5%")
            | ApprovalRequest.callback_status.is_(None),
            ApprovalRequest.decided_at.is_not(None),
        )
        .limit(limit)
    )
    requests = list(result.scalars().all())
    for request in requests:
        if request.callback_attempts >= MAX_ATTEMPTS * 2:
            continue
        await dispatch_decision(
            approval=request,
            action_id=request.action_id,
            event="approval.decided.retry",
        )
    return len(requests)

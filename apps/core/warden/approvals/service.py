"""Async approval queue — web inbox, Redis pub/sub, time-boxed expiry."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.approvals.timeout import expires_at
from warden.db.models import ApprovalRequest, ApprovalStatus
from warden.ledger.service import AuditLedger

PENDING_ZSET = "warden:approvals:pending"
APPROVAL_CHANNEL = "warden:approvals:events"


@dataclass
class ApprovalResult:
    approval_id: UUID
    status: ApprovalStatus
    decided_by: UUID | None = None
    decided_at: datetime | None = None
    action_id: UUID | None = None


def _primary_assignee(approvers: list[str]) -> str | None:
    for approver in approvers:
        if approver.startswith("role:"):
            return approver.removeprefix("role:")
    return approvers[0] if approvers else None


class ApprovalService:
    def __init__(self, session: AsyncSession, redis: aioredis.Redis):
        self.session = session
        self.redis = redis

    async def create_request(
        self,
        *,
        action_id: UUID,
        approvers: list[str],
        timeout: str | None = "15m",
        on_timeout: str = "deny",
        channel: str = "web",
        callback_url: str | None = None,
        callback_secret: str | None = None,
    ) -> ApprovalRequest:
        expiry = expires_at(timeout)
        request = ApprovalRequest(
            action_id=action_id,
            status=ApprovalStatus.PENDING,
            assignee_role=_primary_assignee(approvers),
            channel=channel,
            expires_at=expiry,
            callback_url=callback_url,
            callback_secret=callback_secret,
        )
        self.session.add(request)
        await self.session.flush()

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="approval.requested",
            action_id=action_id,
            actor="approval_service",
            payload={
                "approval_id": str(request.id),
                "approvers": approvers,
                "timeout": timeout,
                "on_timeout": on_timeout,
                "expires_at": expiry.isoformat(),
            },
        )

        await self.redis.zadd(PENDING_ZSET, {str(request.id): expiry.timestamp()})
        await self.redis.publish(
            APPROVAL_CHANNEL,
            f"created:{request.id}:{action_id}",
        )

        return request

    async def get(self, approval_id: UUID) -> ApprovalRequest | None:
        request = await self.session.get(ApprovalRequest, approval_id)
        if request is None:
            return None
        if request.status == ApprovalStatus.PENDING:
            await self._expire_if_needed(request)
        return request

    async def list_pending(
        self,
        *,
        role: str | None = None,
        limit: int = 50,
    ) -> list[ApprovalRequest]:
        query = (
            select(ApprovalRequest)
            .where(ApprovalRequest.status == ApprovalStatus.PENDING)
            .order_by(ApprovalRequest.created_at.desc())
            .limit(limit)
        )
        if role:
            query = query.where(ApprovalRequest.assignee_role == role)

        result = await self.session.execute(query)
        pending = list(result.scalars().all())

        expired_any = False
        for request in pending:
            if await self._expire_if_needed(request):
                expired_any = True

        if expired_any:
            await self.session.commit()
            result = await self.session.execute(query)
            pending = list(result.scalars().all())

        return pending

    async def list_history(
        self,
        *,
        status: ApprovalStatus | None = None,
        limit: int = 100,
    ) -> list[ApprovalRequest]:
        query = select(ApprovalRequest).order_by(ApprovalRequest.created_at.desc()).limit(limit)
        if status:
            query = query.where(ApprovalRequest.status == status)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def decide(
        self,
        approval_id: UUID,
        *,
        approved: bool,
        decided_by: UUID | None = None,
        edited_payload: dict | None = None,
    ) -> ApprovalResult:
        request = await self.get(approval_id)
        if request is None:
            raise ValueError(f"Approval {approval_id} not found")
        if request.status != ApprovalStatus.PENDING:
            raise ValueError(f"Approval {approval_id} is already {request.status.value}")

        now = datetime.now(UTC)
        if approved and edited_payload is not None:
            request.status = ApprovalStatus.EDITED
            request.edited_payload = edited_payload
        else:
            request.status = ApprovalStatus.APPROVED if approved else ApprovalStatus.DENIED

        request.decided_by = decided_by
        request.decided_at = now

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="approval.decided",
            action_id=request.action_id,
            actor=str(decided_by) if decided_by else "human",
            payload={
                "approval_id": str(request.id),
                "status": request.status.value,
                "approved": approved,
            },
        )

        await self.redis.zrem(PENDING_ZSET, str(request.id))
        await self.redis.publish(
            APPROVAL_CHANNEL,
            f"decided:{request.id}:{request.status.value}",
        )

        if request.callback_url:
            from warden.approvals.webhooks import dispatch_decision

            await dispatch_decision(
                approval=request,
                action_id=request.action_id,
                event="approval.decided",
            )

        return ApprovalResult(
            approval_id=request.id,
            status=request.status,
            decided_by=decided_by,
            decided_at=now,
            action_id=request.action_id,
        )

    async def expire_due(self, *, limit: int = 100) -> int:
        """Expire pending approvals past their deadline. Returns count expired."""
        now = datetime.now(UTC).timestamp()
        due_ids = await self.redis.zrangebyscore(PENDING_ZSET, "-inf", now, start=0, num=limit)
        expired = 0

        for raw_id in due_ids:
            approval_id = UUID(raw_id)
            request = await self.session.get(ApprovalRequest, approval_id)
            if request and request.status == ApprovalStatus.PENDING:
                await self._mark_expired(request)
                expired += 1

        if expired:
            await self.session.commit()

        return expired

    async def _expire_if_needed(self, request: ApprovalRequest) -> bool:
        if request.status != ApprovalStatus.PENDING:
            return False
        if request.expires_at and request.expires_at <= datetime.now(UTC):
            await self._mark_expired(request)
            return True
        return False

    async def _mark_expired(self, request: ApprovalRequest) -> None:
        request.status = ApprovalStatus.EXPIRED
        request.decided_at = datetime.now(UTC)

        ledger = AuditLedger(self.session)
        await ledger.append(
            event_type="approval.expired",
            action_id=request.action_id,
            actor="approval_service",
            payload={
                "approval_id": str(request.id),
                "on_timeout": "deny",
            },
        )

        await self.redis.zrem(PENDING_ZSET, str(request.id))
        await self.redis.publish(
            APPROVAL_CHANNEL,
            f"expired:{request.id}",
        )

        if request.callback_url:
            from warden.approvals.webhooks import dispatch_decision

            await dispatch_decision(
                approval=request,
                action_id=request.action_id,
                event="approval.expired",
            )

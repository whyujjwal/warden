import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import AuditEvent
from warden.ledger.chain import GENESIS_HASH, compute_event_hash


class AuditLedger:
    """Append-only, hash-chained audit ledger."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def _next_seq_and_prev_hash(self) -> tuple[int, str]:
        result = await self.session.execute(
            select(AuditEvent.seq, AuditEvent.hash).order_by(AuditEvent.seq.desc()).limit(1)
        )
        row = result.first()
        if row is None:
            return 1, GENESIS_HASH
        return row.seq + 1, row.hash

    async def append(
        self,
        *,
        event_type: str,
        payload: dict[str, Any],
        action_id: uuid.UUID | None = None,
        actor: str | None = None,
        policy_version: int | None = None,
    ) -> AuditEvent:
        seq, prev_hash = await self._next_seq_and_prev_hash()
        event_hash = compute_event_hash(prev_hash, payload)

        event = AuditEvent(
            seq=seq,
            action_id=action_id,
            event_type=event_type,
            actor=actor,
            policy_version=policy_version,
            payload_snapshot=payload,
            prev_hash=prev_hash,
            hash=event_hash,
        )
        self.session.add(event)
        await self.session.flush()
        return event

    async def verify_integrity(self) -> tuple[bool, int]:
        """Verify full chain. Returns (valid, event_count)."""
        result = await self.session.execute(select(AuditEvent).order_by(AuditEvent.seq))
        events = result.scalars().all()

        expected_prev = GENESIS_HASH
        for event in events:
            if event.prev_hash != expected_prev:
                return False, len(events)
            computed = compute_event_hash(event.prev_hash, event.payload_snapshot)
            if computed != event.hash:
                return False, len(events)
            expected_prev = event.hash

        return True, len(events)

    async def count(self) -> int:
        result = await self.session.execute(select(func.count()).select_from(AuditEvent))
        return result.scalar_one()

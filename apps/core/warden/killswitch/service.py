"""Global and per-agent emergency stop — persisted in Redis."""

from uuid import UUID

import redis.asyncio as aioredis
from sqlalchemy.ext.asyncio import AsyncSession

from warden.db.models import Agent, AgentStatus
from warden.ledger.service import AuditLedger

GLOBAL_HALT_KEY = "warden:killswitch:global"
QUARANTINE_SET = "warden:killswitch:quarantined"


class KillSwitchService:
    def __init__(self, redis: aioredis.Redis):
        self.redis = redis

    async def trigger_global(self, session: AsyncSession | None = None) -> None:
        await self.redis.set(GLOBAL_HALT_KEY, "1")
        if session:
            ledger = AuditLedger(session)
            await ledger.append(
                event_type="killswitch.triggered",
                actor="admin",
                payload={"scope": "global"},
            )

    async def trigger_agent(
        self,
        agent_id: UUID,
        session: AsyncSession | None = None,
    ) -> None:
        await self.redis.sadd(QUARANTINE_SET, str(agent_id))
        if session:
            agent = await session.get(Agent, agent_id)
            if agent:
                agent.status = AgentStatus.QUARANTINED

            ledger = AuditLedger(session)
            await ledger.append(
                event_type="killswitch.triggered",
                action_id=None,
                actor="admin",
                payload={"scope": "agent", "agent_id": str(agent_id)},
            )

    async def is_halted(self, agent_id: UUID | None = None) -> bool:
        if await self.redis.get(GLOBAL_HALT_KEY):
            return True
        if agent_id and await self.redis.sismember(QUARANTINE_SET, str(agent_id)):
            return True
        return False

    async def reset(self, session: AsyncSession | None = None) -> None:
        await self.redis.delete(GLOBAL_HALT_KEY)
        await self.redis.delete(QUARANTINE_SET)
        if session:
            ledger = AuditLedger(session)
            await ledger.append(
                event_type="killswitch.reset",
                actor="admin",
                payload={},
            )

    async def get_status(self) -> dict:
        global_halt = bool(await self.redis.get(GLOBAL_HALT_KEY))
        quarantined = await self.redis.smembers(QUARANTINE_SET)
        return {
            "global_halt": global_halt,
            "quarantined_agents": sorted(quarantined),
            "active": global_halt or bool(quarantined),
        }

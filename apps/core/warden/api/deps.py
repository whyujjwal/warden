import asyncio

import redis.asyncio as aioredis
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from warden.approvals.service import ApprovalService
from warden.db.session import get_session
from warden.killswitch.service import KillSwitchService
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.service import OrchestratorService
from warden.policy.engine import PolicyEngine
from warden.ratelimit.service import RateLimitService

_policy_engine = PolicyEngine()


def get_redis(request: Request) -> aioredis.Redis:
    return request.app.state.redis


def get_policy_engine() -> PolicyEngine:
    return _policy_engine


def set_policy_engine(engine: PolicyEngine) -> None:
    global _policy_engine
    _policy_engine = engine


async def get_approval_service(
    session: AsyncSession = Depends(get_session),
    redis: aioredis.Redis = Depends(get_redis),
) -> ApprovalService:
    return ApprovalService(session, redis)


async def get_kill_switch(redis: aioredis.Redis = Depends(get_redis)) -> KillSwitchService:
    return KillSwitchService(redis)


async def get_rate_limiter(redis: aioredis.Redis = Depends(get_redis)) -> RateLimitService:
    return RateLimitService(redis)


async def get_orchestrator_service(
    session: AsyncSession = Depends(get_session),
    redis: aioredis.Redis = Depends(get_redis),
) -> OrchestratorService:
    return OrchestratorService(session, RunQueue(redis))


async def expiry_worker(app) -> None:
    """Background loop that expires overdue approval requests."""
    from warden.db.session import async_session_factory

    while True:
        try:
            async with async_session_factory() as session:
                service = ApprovalService(session, app.state.redis)
                count = await service.expire_due()
                if count:
                    await session.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        await asyncio.sleep(30)


async def callback_replay_worker(app) -> None:
    """Background loop that retries failed approval callbacks."""
    from warden.approvals.webhooks import replay_failed_callbacks
    from warden.db.session import async_session_factory

    while True:
        try:
            async with async_session_factory() as session:
                count = await replay_failed_callbacks(session)
                if count:
                    await session.commit()
        except asyncio.CancelledError:
            raise
        except Exception:
            pass
        await asyncio.sleep(60)

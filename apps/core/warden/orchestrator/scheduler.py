"""Cron scheduler tick — due schedules, delayed runs, TTL expiry."""

from __future__ import annotations

import asyncio
import logging

import redis.asyncio as aioredis

from warden.config import settings
from warden.db.session import async_session_factory
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.service import OrchestratorService

logger = logging.getLogger(__name__)


async def scheduler_tick(redis: aioredis.Redis) -> dict[str, int]:
    """Single scheduler cycle: cron schedules, delayed promotion, TTL expiry."""
    queue = RunQueue(redis)
    stats = {"schedules": 0, "delayed": 0, "expired": 0, "timed_out": 0, "crashed": 0, "waits_expired": 0}

    async with async_session_factory() as session:
        orch = OrchestratorService(session, queue)
        scheduled = await orch.tick_schedules()
        stats["schedules"] = len(scheduled)

        delayed = await orch.promote_delayed_runs()
        stats["delayed"] = len(delayed)

        stats["expired"] = await orch.expire_stale_runs()
        stats["timed_out"] = await orch.expire_long_running_runs()
        stats["waits_expired"] = await orch.expire_wait_tokens()
        stats["crashed"] = await orch.mark_stale_executing_as_crashed()
        await session.commit()

    if any(stats.values()):
        logger.info("Scheduler tick: %s", stats)
    return stats


async def scheduler_worker(
    redis: aioredis.Redis,
    *,
    stop_event: asyncio.Event | None = None,
    interval_seconds: int | None = None,
) -> None:
    """Background loop that drives cron schedules and delayed runs."""
    stop = stop_event or asyncio.Event()
    interval = interval_seconds or settings.scheduler_interval_seconds
    logger.info("Scheduler worker started (interval=%ss)", interval)

    while not stop.is_set():
        try:
            await scheduler_tick(redis)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Scheduler tick failed")

        await asyncio.sleep(interval)

    logger.info("Scheduler worker stopped")

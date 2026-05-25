"""Entry point: python -m warden_worker.main

Runs the run-queue consumer and cron scheduler as separate asyncio tasks.
Requires Postgres, Redis, and migrated schema (alembic upgrade head).
"""

from __future__ import annotations

import asyncio
import logging
import signal

import redis.asyncio as aioredis

from warden.config import settings
from warden.orchestrator.scheduler import scheduler_worker
from warden.orchestrator.worker_loop import run_queue_worker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("warden_worker")


async def _run() -> None:
    redis = aioredis.from_url(settings.redis_url, decode_responses=True)
    stop = asyncio.Event()

    def _request_stop(*_args: object) -> None:
        logger.info("Shutdown requested")
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _request_stop)
        except NotImplementedError:
            pass

    workers = [
        asyncio.create_task(run_queue_worker(redis, stop_event=stop), name="run-queue"),
        asyncio.create_task(scheduler_worker(redis, stop_event=stop), name="scheduler"),
    ]

    try:
        while not stop.is_set():
            await asyncio.sleep(0.5)
    finally:
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)
        await redis.aclose()
        logger.info("Worker process exited")


def main() -> None:
    asyncio.run(_run())


if __name__ == "__main__":
    main()

"""Redis Stream worker — consumes warden:runs:queue and executes task runs."""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

import redis.asyncio as aioredis

from warden.config import settings
from warden.db.session import async_session_factory
from warden.orchestrator.executor import RunExecutor
from warden.orchestrator.queue import RunQueue
from warden.orchestrator.service import OrchestratorService
from warden.orchestrator.status import RunStatus

logger = logging.getLogger(__name__)


async def _process_run(
    *,
    run_id: UUID,
    task_id: str,
    queue: RunQueue,
    redis: aioredis.Redis,
) -> None:
    async with async_session_factory() as session:
        orch = OrchestratorService(session, queue)
        run = await orch.get_run(run_id)
        if not run:
            logger.warning("Run %s not found, skipping", run_id)
            return

        status = RunStatus(run.status)
        if status.is_terminal or status in (
            RunStatus.WAITING,
            RunStatus.WAITING_APPROVAL,
            RunStatus.DELAYED,
        ):
            return

        task = await orch.get_task(task_id)
        if not task:
            await orch.mark_failed(run_id, f"Task not found: {task_id}", retry=False)
            return

        queue_config = task.queue_config or {}
        queue_name = queue_config.get("name", "default")
        limit = int(queue_config.get("concurrency_limit", 10))

        if await queue.is_queue_paused(queue_name):
            await queue.enqueue(run_id=run_id, task_id=task_id, priority=run.priority)
            await asyncio.sleep(1)
            return

        acquired = await queue.acquire_concurrency(queue_name, limit)
        if not acquired:
            await queue.enqueue(run_id=run_id, task_id=task_id, priority=run.priority)
            await asyncio.sleep(0.5)
            return

        try:
            executor = RunExecutor(session, redis, queue=queue)
            await orch.touch_run_heartbeat(run_id)
            await executor.execute(run_id)
            await session.commit()
        except Exception as exc:
            logger.exception("Run %s execution error", run_id)
            await session.rollback()
            async with async_session_factory() as err_session:
                err_orch = OrchestratorService(err_session, queue)
                await err_orch.mark_failed(run_id, str(exc), retry=True)
                await err_session.commit()
        finally:
            await queue.release_concurrency(queue_name)


async def run_queue_worker(
    redis: aioredis.Redis,
    *,
    stop_event: asyncio.Event | None = None,
) -> None:
    """Consume the run queue until stop_event is set."""
    queue = RunQueue(redis)
    await queue.ensure_consumer_group(settings.worker_consumer_group)
    consumer = settings.worker_id
    stop = stop_event or asyncio.Event()

    logger.info(
        "Run queue worker started (group=%s, consumer=%s)",
        settings.worker_consumer_group,
        consumer,
    )

    while not stop.is_set():
        try:
            reclaimed = await queue.reclaim_stale(
                consumer=consumer,
                group=settings.worker_consumer_group,
            )
            batch = reclaimed or await queue.read_batch(
                consumer=consumer,
                group=settings.worker_consumer_group,
                count=settings.worker_batch_size,
                block_ms=settings.worker_poll_block_ms,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Queue read failed")
            await asyncio.sleep(1)
            continue

        if not batch:
            continue

        for msg_id, payload in batch:
            if stop.is_set():
                break
            run_id = UUID(payload["run_id"])
            task_id = payload["task_id"]
            try:
                await _process_run(
                    run_id=run_id,
                    task_id=task_id,
                    queue=queue,
                    redis=redis,
                )
            except Exception:
                logger.exception("Failed processing run %s", run_id)
            finally:
                await queue.ack(msg_id, group=settings.worker_consumer_group)

    logger.info("Run queue worker stopped")

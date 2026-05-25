"""Redis Stream queue for task runs."""

from __future__ import annotations

import json
from uuid import UUID

import redis.asyncio as aioredis

RUN_QUEUE_STREAM = "warden:runs:queue"
RUN_EVENTS_CHANNEL = "warden:runs:events"
RUN_CONCURRENCY_PREFIX = "warden:runs:concurrency:"
RUN_CONSUMER_GROUP = "warden-workers"


class RunQueue:
    def __init__(self, redis: aioredis.Redis):
        self.redis = redis

    async def enqueue(
        self,
        *,
        run_id: UUID,
        task_id: str,
        priority: int = 0,
    ) -> str:
        payload = {
            "run_id": str(run_id),
            "task_id": task_id,
            "priority": priority,
        }
        msg_id = await self.redis.xadd(RUN_QUEUE_STREAM, {"data": json.dumps(payload)})
        await self.publish_event("run.queued", {"run_id": str(run_id), "task_id": task_id})
        return msg_id

    async def publish_event(self, event_type: str, data: dict) -> None:
        await self.redis.publish(
            RUN_EVENTS_CHANNEL,
            json.dumps({"type": event_type, **data}),
        )

    async def acquire_concurrency(self, queue_name: str, limit: int) -> bool:
        key = f"{RUN_CONCURRENCY_PREFIX}{queue_name}"
        current = await self.redis.incr(key)
        if current > limit:
            await self.redis.decr(key)
            return False
        return True

    async def release_concurrency(self, queue_name: str) -> None:
        key = f"{RUN_CONCURRENCY_PREFIX}{queue_name}"
        await self.redis.decr(key)

    async def set_queue_paused(self, queue_name: str, paused: bool) -> None:
        await self.redis.set(f"warden:queue:paused:{queue_name}", "1" if paused else "0")

    async def is_queue_paused(self, queue_name: str) -> bool:
        return (await self.redis.get(f"warden:queue:paused:{queue_name}")) == "1"

    async def get_queue_depth(self) -> int:
        try:
            info = await self.redis.xlen(RUN_QUEUE_STREAM)
            return int(info)
        except Exception:
            return 0

    async def ensure_consumer_group(self, group: str = RUN_CONSUMER_GROUP) -> None:
        try:
            await self.redis.xgroup_create(
                RUN_QUEUE_STREAM, group, id="0", mkstream=True
            )
        except aioredis.ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise

    async def read_batch(
        self,
        *,
        consumer: str,
        group: str = RUN_CONSUMER_GROUP,
        count: int = 10,
        block_ms: int = 5000,
    ) -> list[tuple[str, dict]]:
        raw = await self.redis.xreadgroup(
            groupname=group,
            consumername=consumer,
            streams={RUN_QUEUE_STREAM: ">"},
            count=count,
            block=block_ms,
        )
        messages: list[tuple[str, dict]] = []
        for _stream, entries in raw or []:
            for msg_id, fields in entries:
                data = fields.get("data") or fields.get(b"data")
                if isinstance(data, bytes):
                    data = data.decode()
                messages.append((msg_id, json.loads(data)))
        return messages

    async def ack(
        self, msg_id: str, group: str = RUN_CONSUMER_GROUP
    ) -> None:
        await self.redis.xack(RUN_QUEUE_STREAM, group, msg_id)

    async def reclaim_stale(
        self,
        *,
        consumer: str,
        group: str = RUN_CONSUMER_GROUP,
        min_idle_ms: int = 120_000,
        count: int = 10,
    ) -> list[tuple[str, dict]]:
        """Claim messages idle longer than min_idle_ms (worker crash recovery)."""
        pending = await self.redis.xpending_range(
            RUN_QUEUE_STREAM,
            group,
            min="-",
            max="+",
            count=count,
        )
        reclaimed: list[tuple[str, dict]] = []
        for entry in pending:
            idle = entry.get("time_since_delivered") or entry.get("idle", 0)
            if idle < min_idle_ms:
                continue
            msg_id = entry["message_id"]
            claimed = await self.redis.xclaim(
                RUN_QUEUE_STREAM,
                group,
                consumer,
                min_idle_time=min_idle_ms,
                message_ids=[msg_id],
            )
            for _stream, items in claimed or []:
                for claimed_id, fields in items:
                    data = fields.get("data") or fields.get(b"data")
                    if isinstance(data, bytes):
                        data = data.decode()
                    reclaimed.append((claimed_id, json.loads(data)))
        return reclaimed

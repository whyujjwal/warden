"""Per-agent sliding-window rate limits — defends against runaway loops.

Redis-backed sorted-set window. Adds ~0.5ms to the hot path; ALLOW stays fast
because we only call this for actions that reach an evaluation gate.
"""

from dataclasses import dataclass
from time import time
from uuid import UUID

import redis.asyncio as aioredis

KEY_PREFIX = "warden:ratelimit:agent"


@dataclass
class RateLimitDecision:
    allowed: bool
    count: int
    limit: int
    window_seconds: int
    retry_after: float | None


class RateLimitService:
    def __init__(self, redis: aioredis.Redis, *, limit: int = 60, window_seconds: int = 60):
        self.redis = redis
        self.limit = limit
        self.window_seconds = window_seconds

    def _key(self, agent_id: UUID) -> str:
        return f"{KEY_PREFIX}:{agent_id}"

    async def check(self, agent_id: UUID, *, weight: int = 1) -> RateLimitDecision:
        now = time()
        cutoff = now - self.window_seconds
        key = self._key(agent_id)

        pipe = self.redis.pipeline()
        pipe.zremrangebyscore(key, "-inf", cutoff)
        pipe.zcard(key)
        _, count = await pipe.execute()

        if count + weight > self.limit:
            oldest = await self.redis.zrange(key, 0, 0, withscores=True)
            retry = (oldest[0][1] + self.window_seconds - now) if oldest else self.window_seconds
            return RateLimitDecision(
                allowed=False,
                count=int(count),
                limit=self.limit,
                window_seconds=self.window_seconds,
                retry_after=max(0.0, retry),
            )

        for _ in range(weight):
            await self.redis.zadd(key, {f"{now}:{count}:{_}": now})
            count += 1
        await self.redis.expire(key, self.window_seconds * 2)
        return RateLimitDecision(
            allowed=True,
            count=int(count),
            limit=self.limit,
            window_seconds=self.window_seconds,
            retry_after=None,
        )

    async def status(self, agent_id: UUID) -> RateLimitDecision:
        now = time()
        cutoff = now - self.window_seconds
        key = self._key(agent_id)
        await self.redis.zremrangebyscore(key, "-inf", cutoff)
        count = await self.redis.zcard(key)
        return RateLimitDecision(
            allowed=count < self.limit,
            count=int(count),
            limit=self.limit,
            window_seconds=self.window_seconds,
            retry_after=None,
        )

    async def reset(self, agent_id: UUID) -> None:
        await self.redis.delete(self._key(agent_id))

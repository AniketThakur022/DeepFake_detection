"""Message bus that carries handshake messages to connected devices.

One channel per device. With VK_REDIS_URL set, Redis pub/sub is used, so any API worker can
reach a device connected to another worker. Without it, an in-process bus is used (one worker).
"""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class MemoryBus:
    def __init__(self) -> None:
        self._subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    async def publish(self, channel: str, message: dict) -> None:
        for q in list(self._subs.get(channel, ())):
            q.put_nowait(message)

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[asyncio.Queue]:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self._subs[channel].add(q)
        try:
            yield q
        finally:
            self._subs[channel].discard(q)
            if not self._subs[channel]:
                self._subs.pop(channel, None)

    async def close(self) -> None:
        self._subs.clear()


class RedisBus:
    def __init__(self, url: str) -> None:
        import redis.asyncio as aredis

        self._redis = aredis.Redis.from_url(url, decode_responses=True)

    async def publish(self, channel: str, message: dict) -> None:
        await self._redis.publish(f"vk:dev:{channel}", json.dumps(message))

    @asynccontextmanager
    async def subscribe(self, channel: str) -> AsyncIterator[asyncio.Queue]:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        pubsub = self._redis.pubsub()
        await pubsub.subscribe(f"vk:dev:{channel}")

        async def pump() -> None:
            async for m in pubsub.listen():
                if m.get("type") == "message":
                    try:
                        q.put_nowait(json.loads(m["data"]))
                    except (asyncio.QueueFull, ValueError):
                        pass

        task = asyncio.create_task(pump())
        try:
            yield q
        finally:
            task.cancel()
            await pubsub.unsubscribe()
            await pubsub.aclose()

    async def ping(self) -> bool:
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False

    async def close(self) -> None:
        await self._redis.aclose()


def make_bus(redis_url: str = ""):
    return RedisBus(redis_url) if redis_url else MemoryBus()

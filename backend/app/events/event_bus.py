import asyncio
from collections import defaultdict
from datetime import datetime
from typing import Any

from app.schemas.common import EventEnvelope


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[EventEnvelope]]] = defaultdict(set)

    async def publish(
        self, call_id: str, event_type: str, payload: dict[str, Any]
    ) -> EventEnvelope:
        envelope = EventEnvelope(
            type=event_type,
            call_id=call_id,
            payload=payload,
            created_at=datetime.utcnow(),
        )
        for queue in list(self._subscribers[call_id]):
            await queue.put(envelope)
        return envelope

    async def subscribe(self, call_id: str) -> asyncio.Queue[EventEnvelope]:
        queue: asyncio.Queue[EventEnvelope] = asyncio.Queue(maxsize=250)
        self._subscribers[call_id].add(queue)
        return queue

    def unsubscribe(self, call_id: str, queue: asyncio.Queue[EventEnvelope]) -> None:
        self._subscribers[call_id].discard(queue)
        if not self._subscribers[call_id]:
            self._subscribers.pop(call_id, None)


event_bus = EventBus()

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Deque, Dict

@dataclass
class AutomationEvent:
    timestamp: str
    lane: str
    action: str
    payload: Dict[str, Any]


class AutomationEventBus:
    def __init__(self, max_events: int = 200):
        self._queue: Deque[AutomationEvent] = deque(maxlen=max_events)
        self._listeners: Dict[int, asyncio.Queue[AutomationEvent]] = {}
        self._counter = 0
        self._lock = asyncio.Lock()

    async def publish(self, lane: str, action: str, payload: Dict[str, Any] | None = None):
        event = AutomationEvent(
            timestamp=datetime.utcnow().isoformat(),
            lane=lane,
            action=action,
            payload=payload or {},
        )
        self._queue.append(event)
        async with self._lock:
            for queue in list(self._listeners.values()):
                await queue.put(event)

    async def subscribe(self) -> tuple[int, asyncio.Queue[AutomationEvent]]:
        queue: asyncio.Queue[AutomationEvent] = asyncio.Queue()
        async with self._lock:
            self._counter += 1
            listener_id = self._counter
            self._listeners[listener_id] = queue
        return listener_id, queue

    async def unsubscribe(self, listener_id: int):
        async with self._lock:
            self._listeners.pop(listener_id, None)

    def latest_events(self) -> Deque[AutomationEvent]:
        return self._queue.copy()

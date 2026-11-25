from __future__ import annotations

import asyncio
import threading
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Event:
    id: int
    event: str
    data: dict[str, object]


class EventBroker:
    def __init__(self, ring_size: int = 1000) -> None:
        self._ring: deque[Event] = deque(maxlen=ring_size)
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()
        self._next_id = 0

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def publish(self, event_name: str, data: dict[str, object]) -> None:
        with self._lock:
            self._next_id += 1
            event = Event(id=self._next_id, event=event_name, data=data)
            self._ring.append(event)
            subscribers = list(self._subscribers)
            loop = self._loop
        if loop is None or loop.is_closed():
            return
        for queue in subscribers:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except RuntimeError:
                continue

    def subscribe(
        self, last_event_id: int | None
    ) -> tuple[asyncio.Queue[Event], list[Event], bool]:
        with self._lock:
            queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=200)
            self._subscribers.add(queue)
            events = list(self._ring)
        if last_event_id is None:
            return queue, [], False
        replay = [event for event in events if event.id > last_event_id]
        oldest = events[0].id if events else None
        resync = oldest is not None and last_event_id < oldest - 1
        return queue, replay, resync

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        with self._lock:
            self._subscribers.discard(queue)

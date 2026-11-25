from __future__ import annotations

import asyncio

import pytest

from app.adapters.events import EventBroker


@pytest.mark.asyncio
async def test_publish_delivers_to_subscriber_and_replays() -> None:
    broker = EventBroker(ring_size=2)
    broker.bind_loop(asyncio.get_running_loop())
    queue, replay, resync = broker.subscribe(None)
    assert replay == []
    assert resync is False

    broker.publish("task.progress", {"task_id": 1, "counts": {"scanned": 10}})
    event = await asyncio.wait_for(queue.get(), timeout=1.0)

    assert event.event == "task.progress"
    assert event.data["task_id"] == 1
    broker.unsubscribe(queue)

    replay_queue, replay_events, replay_resync = broker.subscribe(event.id - 1)
    assert [item.id for item in replay_events] == [event.id]
    assert replay_resync is False
    broker.unsubscribe(replay_queue)


@pytest.mark.asyncio
async def test_subscribe_requests_resync_when_event_is_too_old() -> None:
    broker = EventBroker(ring_size=2)
    broker.bind_loop(asyncio.get_running_loop())
    for index in range(4):
        broker.publish("task.progress", {"index": index})

    queue, replay, resync = broker.subscribe(1)

    assert resync is True
    assert [event.data["index"] for event in replay] == [2, 3]
    broker.unsubscribe(queue)

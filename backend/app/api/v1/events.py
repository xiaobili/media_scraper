from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.adapters.events import Event, EventBroker
from app.api.deps import SessionDep, get_event_broker

router = APIRouter(prefix="/api/v1", tags=["events"])


def _format(event: Event) -> str:
    data = json.dumps(event.data, ensure_ascii=False)
    return f"id: {event.id}\nevent: {event.event}\ndata: {data}\n\n"


@router.get("/events")
async def events(
    request: Request,
    _session: SessionDep,
    broker: Annotated[EventBroker, Depends(get_event_broker)],
) -> StreamingResponse:
    last_id: int | None = None
    raw_last_id = request.headers.get("Last-Event-ID")
    if raw_last_id is not None:
        try:
            last_id = int(raw_last_id)
        except ValueError:
            last_id = None
    queue, replay, resync = broker.subscribe(last_id)

    async def generator() -> AsyncIterator[str]:
        try:
            if resync:
                yield "event: resync\ndata: {}\n\n"
            for event in replay:
                yield _format(event)
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except TimeoutError:
                    yield "event: heartbeat\ndata: {}\n\n"
                    continue
                yield _format(event)
        finally:
            broker.unsubscribe(queue)

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

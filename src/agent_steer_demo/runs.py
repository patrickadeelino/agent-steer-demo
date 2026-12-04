"""State of one run: event log, correction inbox and the lock that guards both."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from functools import partial
from typing import Literal

type Status = Literal["running", "completed", "max_steps", "failed"]


@dataclass(frozen=True, slots=True)
class Event:
    id: int
    type: str
    data: dict[str, object]


@dataclass(frozen=True, slots=True)
class Correction:
    id: str
    text: str
    accepted_at: float


class Run:
    """One agent run. Status, inbox and events change only under `_changed`."""

    def __init__(
        self, run_id: str, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.id = run_id
        self.clock = clock
        self.status: Status = "running"
        self._events: list[Event] = []
        self._inbox: list[Correction] = []
        self._accepted: set[str] = set()
        self._epoch = 0  # bumped by drop_streams; a reader ends when it changes
        # The run's lock, and the signal that wakes SSE readers on a new event.
        self._changed = asyncio.Condition()

    async def emit(self, event_type: str, data: dict[str, object]) -> Event:
        async with self._changed:
            return self._append(event_type, data)

    async def accept(self, message_id: str, text: str) -> bool:
        """Queue a correction. False means the run is over (HTTP 409)."""
        async with self._changed:
            if message_id in self._accepted:
                return True
            if self.status != "running":
                return False
            self._accepted.add(message_id)
            self._inbox.append(Correction(message_id, text, self.clock()))
            self._append("user.message.accepted", {"id": message_id, "text": text})
            return True

    async def drain(self) -> list[Correction]:
        """Take every pending correction, in arrival order."""
        async with self._changed:
            return self._take_inbox()

    async def finish(self) -> list[Correction]:
        """End of turn: pending corrections keep the run going; none closes it."""
        async with self._changed:
            pending = self._take_inbox()
            if pending:
                return pending
            self._close("completed", unread=[])
            return []

    async def stop_at_max_steps(self) -> None:
        async with self._changed:
            unread = [correction.id for correction in self._take_inbox()]
            self._close("max_steps", unread)

    async def fail(self, message: str) -> None:
        async with self._changed:
            unread = [correction.id for correction in self._take_inbox()]
            self._close("failed", unread, error=message)

    async def drop_streams(self) -> None:
        """Demo only: end every open SSE stream; the run goes on."""
        async with self._changed:
            self._epoch += 1
            self._changed.notify_all()

    async def events_after(self, last_id: int) -> AsyncIterator[Event]:
        """Yield events with id > last_id; end when the run closes or streams drop."""
        epoch = self._epoch
        while True:
            async with self._changed:
                await self._changed.wait_for(partial(self._has_news, last_id, epoch))
                batch = self._events[last_id:]
                ended = self.status != "running" or self._epoch != epoch
            for event in batch:
                yield event
            if ended:
                return
            last_id += len(batch)

    def _has_news(self, last_id: int, epoch: int) -> bool:
        if len(self._events) > last_id:
            return True
        if self._epoch != epoch:
            return True
        return self.status != "running"

    def _append(self, event_type: str, data: dict[str, object]) -> Event:
        event = Event(len(self._events) + 1, event_type, data)
        self._events.append(event)
        self._changed.notify_all()
        return event

    def _take_inbox(self) -> list[Correction]:
        taken, self._inbox = self._inbox, []
        return taken

    def _close(self, status: Status, unread: list[str], error: str = "") -> None:
        self.status = status
        data: dict[str, object] = {"status": status}
        if unread:
            data["unread"] = unread
        if error:
            data["error"] = error
        self._append("run.completed", data)

import asyncio

import pytest

from agent_steer_demo.runs import Correction, Event, Run


async def take(run: Run, last_id: int, count: int) -> list[Event]:
    events: list[Event] = []
    async for event in run.events_after(last_id):
        events.append(event)
        if len(events) == count:
            break
    return events


async def read_all(run: Run, last_id: int) -> list[Event]:
    return [event async for event in run.events_after(last_id)]


def test_emit_numbers_events_from_one() -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        await run.emit("run.started", {})
        await run.emit("tool.called", {"name": "read_file"})
        return await asyncio.wait_for(take(run, 0, 2), timeout=1)

    assert asyncio.run(scenario()) == [
        Event(1, "run.started", {}),
        Event(2, "tool.called", {"name": "read_file"}),
    ]


def test_accept_queues_correction_and_emits_accepted_when_running() -> None:
    async def scenario() -> tuple[bool, list[Correction], list[Event]]:
        run = Run("r1", clock=lambda: 5.0)
        accepted = await run.accept("m1", "olhe só services/")
        events = await asyncio.wait_for(take(run, 0, 1), timeout=1)
        return accepted, await run.drain(), events

    assert asyncio.run(scenario()) == (
        True,
        [Correction("m1", "olhe só services/", 5.0)],
        [Event(1, "user.message.accepted", {"id": "m1", "text": "olhe só services/"})],
    )


def test_accept_keeps_first_text_when_id_repeats_while_running() -> None:
    async def scenario() -> tuple[bool, bool, list[Correction]]:
        run = Run("r1", clock=lambda: 5.0)
        first = await run.accept("m1", "olhe só services/")
        second = await run.accept("m1", "texto diferente")
        return first, second, await run.drain()

    assert asyncio.run(scenario()) == (
        True,
        True,
        [Correction("m1", "olhe só services/", 5.0)],
    )


def test_accept_returns_false_when_run_completed_and_id_is_new() -> None:
    async def scenario() -> bool:
        run = Run("r1")
        await run.finish()
        return await run.accept("m1", "tarde demais")

    assert asyncio.run(scenario()) is False


def test_accept_returns_true_without_event_when_id_retried_after_completion() -> None:
    async def scenario() -> tuple[bool, list[Event]]:
        run = Run("r1")
        await run.accept("m1", "olhe só services/")
        await run.drain()
        await run.finish()
        retried = await run.accept("m1", "olhe só services/")
        return retried, await read_all(run, 0)

    retried, events = asyncio.run(scenario())
    assert retried is True
    assert [event.type for event in events] == [
        "user.message.accepted",
        "run.completed",
    ]


def test_drain_returns_corrections_in_arrival_order_and_empties_inbox() -> None:
    async def scenario() -> tuple[list[str], list[Correction]]:
        ticks = iter([1.0, 2.0])
        run = Run("r1", clock=lambda: next(ticks))
        await run.accept("m1", "primeira")
        await run.accept("m2", "segunda")
        first = [correction.id for correction in await run.drain()]
        return first, await run.drain()

    assert asyncio.run(scenario()) == (["m1", "m2"], [])


def test_finish_returns_pending_and_keeps_running_when_inbox_has_corrections() -> None:
    async def scenario() -> tuple[list[str], str, list[str]]:
        run = Run("r1")
        await run.accept("m1", "chegou no fim do turno")
        pending = [correction.id for correction in await run.finish()]
        events = await asyncio.wait_for(take(run, 0, 1), timeout=1)
        return pending, run.status, [event.type for event in events]

    assert asyncio.run(scenario()) == (["m1"], "running", ["user.message.accepted"])


def test_finish_completes_run_when_inbox_is_empty() -> None:
    async def scenario() -> tuple[str, list[Event]]:
        run = Run("r1")
        await run.finish()
        return run.status, await read_all(run, 0)

    assert asyncio.run(scenario()) == (
        "completed",
        [Event(1, "run.completed", {"status": "completed"})],
    )


def test_stop_at_max_steps_reports_unread_corrections() -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        await run.accept("m1", "não deu tempo")
        await run.stop_at_max_steps()
        return await read_all(run, 1)

    assert asyncio.run(scenario()) == [
        Event(2, "run.completed", {"status": "max_steps", "unread": ["m1"]}),
    ]


@pytest.mark.parametrize(
    ("last_id", "expected_ids"), [(0, [1, 2, 3]), (1, [2, 3]), (3, []), (5, [])]
)
def test_events_after_replays_only_events_after_last_event_id(
    last_id: int, expected_ids: list[int]
) -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        await run.emit("run.started", {})
        await run.emit("tool.called", {"name": "list_files"})
        await run.finish()
        return await read_all(run, last_id)

    assert [event.id for event in asyncio.run(scenario())] == expected_ids


def test_events_after_wakes_reader_when_new_event_arrives() -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        reader = asyncio.create_task(take(run, 0, 1))
        await asyncio.sleep(0)
        await run.emit("run.started", {})
        return await asyncio.wait_for(reader, timeout=1)

    assert asyncio.run(scenario()) == [Event(1, "run.started", {})]


def test_fail_closes_run_with_error_and_unread_corrections() -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        await run.accept("m1", "não deu tempo")
        await run.fail("RuntimeError: boom")
        return await read_all(run, 1)

    assert asyncio.run(scenario()) == [
        Event(
            2,
            "run.completed",
            {"status": "failed", "unread": ["m1"], "error": "RuntimeError: boom"},
        ),
    ]


def test_drop_streams_ends_open_reader_and_keeps_run_running() -> None:
    async def scenario() -> tuple[list[Event], str]:
        run = Run("r1")
        await run.emit("run.started", {})
        reader = asyncio.create_task(read_all(run, 0))
        await asyncio.sleep(0)
        await run.drop_streams()
        return await asyncio.wait_for(reader, timeout=1), run.status

    assert asyncio.run(scenario()) == ([Event(1, "run.started", {})], "running")


def test_new_reader_after_drop_resumes_from_last_seen_id() -> None:
    async def scenario() -> list[Event]:
        run = Run("r1")
        await run.emit("run.started", {})
        await run.drop_streams()
        await run.emit("tool.called", {"name": "list_files"})
        await run.finish()
        return await read_all(run, 1)

    assert [event.type for event in asyncio.run(scenario())] == [
        "tool.called",
        "run.completed",
    ]

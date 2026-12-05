import asyncio
import json

from agent_steer_demo.loop import (
    SKIPPED_OUTPUT,
    Item,
    LoopSettings,
    ModelReply,
    ToolCall,
    run_agent,
)
from agent_steer_demo.runs import Event, Run
from agent_steer_demo.tools import FileTools

TASK = "Where is the HTTP timeout configured?"
TOOLS = FileTools(
    {
        "legacy/http_client.py": "TIMEOUT = 5\n",
        "services/http.py": "DEFAULT_TIMEOUT = 10\n",
    }
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakePause:
    """Advances the fake clock; may accept a correction on the n-th pause."""

    def __init__(self, run: Run, clock: FakeClock, corrections: dict[int, str]) -> None:
        self.run = run
        self.clock = clock
        self.corrections = corrections
        self.delays: list[float] = []

    async def __call__(self, delay: float) -> None:
        self.delays.append(delay)
        text = self.corrections.get(len(self.delays))
        if text is not None:
            await self.run.accept(f"pause-{len(self.delays)}", text)
        self.clock.now += delay


class FakeModel:
    """Scripted replies; records every input; may accept a correction on the n-th call."""

    def __init__(
        self, run: Run, replies: list[ModelReply], corrections: dict[int, str]
    ) -> None:
        self.run = run
        self.replies = replies
        self.corrections = corrections
        self.seen: list[list[Item]] = []

    async def respond(self, items: list[Item]) -> ModelReply:
        self.seen.append(list(items))
        text = self.corrections.get(len(self.seen))
        if text is not None:
            await self.run.accept(f"model-{len(self.seen)}", text)
        return self.replies[len(self.seen) - 1]


def tool_call_reply(call_id: str, name: str, arguments: dict[str, str]) -> ModelReply:
    args = json.dumps(arguments)
    item: Item = {
        "type": "function_call",
        "call_id": call_id,
        "name": name,
        "arguments": args,
    }
    return ModelReply([item], ToolCall(call_id, name, args))


def answer_reply(text: str) -> ModelReply:
    item: Item = {"type": "message", "role": "assistant", "content": text}
    return ModelReply([item], None, text)


def user(text: str) -> Item:
    return {"role": "user", "content": text}


def output(call_id: str, text: str) -> Item:
    return {"type": "function_call_output", "call_id": call_id, "output": text}


READ_SERVICES = tool_call_reply("c1", "read_file", {"path": "services/http.py"})
READ_LEGACY = tool_call_reply("c2", "read_file", {"path": "legacy/http_client.py"})
DONE = answer_reply("TIMEOUT = 5 in legacy/http_client.py")
CORRECTION = "look at legacy/"


def simulate(
    replies: list[ModelReply],
    during_pause: dict[int, str] | None = None,
    during_model: dict[int, str] | None = None,
    max_steps: int = 12,
) -> tuple[FakeModel, list[Event]]:
    async def scenario() -> tuple[FakeModel, list[Event]]:
        clock = FakeClock()
        run = Run("r1", clock=clock)
        model = FakeModel(run, replies, during_model or {})
        pause = FakePause(run, clock, during_pause or {})
        settings = LoopSettings(
            window=2.0, tool_delay=1.0, max_steps=max_steps, pause=pause
        )
        await run_agent(run, model, TOOLS, TASK, settings)
        return model, [event async for event in run.events_after(0)]

    return asyncio.run(scenario())


def injected(events: list[Event]) -> list[dict[str, object]]:
    return [event.data for event in events if event.type == "user.message.injected"]


def test_runs_tool_and_completes_when_no_correction_arrives() -> None:
    model, events = simulate([READ_SERVICES, DONE])

    assert model.seen[1] == [
        user(TASK),
        *READ_SERVICES.output,
        output("c1", "DEFAULT_TIMEOUT = 10\n"),
    ]
    assert events[0].data == {"task": TASK, "window_ms": 2000, "tool_ms": 1000}
    assert [event.type for event in events] == [
        "run.started",
        "tool.called",
        "tool.result",
        "model.message",
        "run.completed",
    ]


def test_correction_in_decision_window_skips_tool_and_reaches_next_call() -> None:
    model, events = simulate(
        [READ_SERVICES, READ_LEGACY, DONE], during_pause={1: CORRECTION}
    )

    assert model.seen[1] == [
        user(TASK),
        *READ_SERVICES.output,
        output("c1", SKIPPED_OUTPUT),
        user(CORRECTION),
    ]
    assert [event.type for event in events] == [
        "run.started",
        "tool.called",
        "user.message.accepted",
        "tool.skipped",
        "user.message.injected",
        "tool.called",
        "tool.result",
        "model.message",
        "run.completed",
    ]
    assert injected(events) == [
        {"id": "pause-1", "point": "before_tool", "waited_ms": 2000}
    ]


def test_correction_during_tool_enters_after_its_result() -> None:
    model, events = simulate(
        [READ_SERVICES, READ_LEGACY, DONE], during_pause={2: CORRECTION}
    )

    assert model.seen[1] == [
        user(TASK),
        *READ_SERVICES.output,
        output("c1", "DEFAULT_TIMEOUT = 10\n"),
        user(CORRECTION),
    ]
    assert injected(events) == [
        {"id": "pause-2", "point": "after_tool", "waited_ms": 1000}
    ]


def test_correction_during_model_call_skips_the_tool_it_requested() -> None:
    model, events = simulate(
        [READ_SERVICES, READ_LEGACY, DONE], during_model={1: CORRECTION}
    )

    assert model.seen[1][-2:] == [output("c1", SKIPPED_OUTPUT), user(CORRECTION)]
    assert injected(events) == [
        {"id": "model-1", "point": "before_tool", "waited_ms": 2000}
    ]


def test_correction_at_end_of_turn_keeps_run_going() -> None:
    model, events = simulate(
        [DONE, answer_reply("checked services/ too")],
        during_model={1: "check services/ too"},
    )

    assert model.seen[1] == [user(TASK), *DONE.output, user("check services/ too")]
    assert injected(events) == [
        {"id": "model-1", "point": "end_of_turn", "waited_ms": 0}
    ]
    assert events[-1].data == {"status": "completed"}


def test_stops_at_max_steps_when_model_keeps_calling_tools() -> None:
    model, events = simulate([READ_SERVICES, READ_LEGACY], max_steps=2)

    assert len(model.seen) == 2
    assert events[-1].data == {"status": "max_steps"}

import asyncio

from agent_steer_demo.loop import Item, LoopSettings, ModelReply
from agent_steer_demo.registry import RunRegistry
from agent_steer_demo.runs import Event
from agent_steer_demo.tools import FileTools

TOOLS = FileTools({})
DONE = ModelReply(
    [{"type": "message", "role": "assistant", "content": "done"}], None, "done"
)


class ScriptedModel:
    async def respond(self, items: list[Item]) -> ModelReply:
        return DONE


class FailingModel:
    async def respond(self, items: list[Item]) -> ModelReply:
        raise RuntimeError("boom")


async def no_pause(delay: float) -> None:
    return None


def run_to_end(model: ScriptedModel | FailingModel) -> tuple[bool, list[Event]]:
    async def scenario() -> tuple[bool, list[Event]]:
        registry = RunRegistry(model, TOOLS, LoopSettings(pause=no_pause))
        run = registry.start("find the timeout")
        events = [event async for event in run.events_after(0)]
        return registry.find(run.id) is run, events

    return asyncio.run(scenario())


def test_start_registers_run_and_drives_it_to_completion() -> None:
    found, events = run_to_end(ScriptedModel())

    assert found is True
    assert [event.type for event in events] == [
        "run.started",
        "model.message",
        "run.completed",
    ]


def test_start_closes_run_as_failed_when_model_raises() -> None:
    _, events = run_to_end(FailingModel())

    assert events[-1].data == {"status": "failed", "error": "RuntimeError: boom"}


def test_find_returns_none_for_unknown_run() -> None:
    registry = RunRegistry(ScriptedModel(), TOOLS, LoopSettings(pause=no_pause))

    assert registry.find("missing") is None

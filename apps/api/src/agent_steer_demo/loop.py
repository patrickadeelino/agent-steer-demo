"""The agent loop, by hand: model, tool, result, model, with the injection points."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from agent_steer_demo.runs import Correction, Run
from agent_steer_demo.tools import FileTools

type Item = dict[str, object]
type Point = Literal["before_tool", "after_tool", "end_of_turn"]

SKIPPED_OUTPUT = "not executed: the user sent a message before this tool ran"


@dataclass(frozen=True, slots=True)
class ToolCall:
    call_id: str
    name: str
    arguments: str


@dataclass(frozen=True, slots=True)
class ModelReply:
    output: list[Item]  # every output item, reasoning included, to append to the input
    call: ToolCall | None  # parallel_tool_calls=false: at most one call per reply
    text: str = ""


class Model(Protocol):
    async def respond(self, items: list[Item]) -> ModelReply: ...


@dataclass(frozen=True, slots=True)
class LoopSettings:
    window: float = 2.0  # decision window: between the tool request and its run
    tool_delay: float = 1.0  # time the tool takes, so a correction can land during it
    max_steps: int = 12  # model calls per run
    pause: Callable[[float], Awaitable[None]] = asyncio.sleep


async def run_agent(
    run: Run, model: Model, tools: FileTools, task: str, settings: LoopSettings
) -> None:
    items: list[Item] = [{"role": "user", "content": task}]
    await run.emit(
        "run.started",
        {
            "task": task,
            "window_ms": round(settings.window * 1000),
            "tool_ms": round(settings.tool_delay * 1000),
        },
    )
    for _ in range(settings.max_steps):
        reply = await model.respond(items)
        items.extend(reply.output)
        if reply.call is not None:
            await _handle_call(run, tools, items, reply.call, settings)
            continue
        await run.emit("model.message", {"text": reply.text})
        pending = await run.finish()  # end of turn, under the run's lock
        if not pending:
            return
        await _inject(run, items, pending, "end_of_turn")
    await run.stop_at_max_steps()


async def _handle_call(
    run: Run,
    tools: FileTools,
    items: list[Item],
    call: ToolCall,
    settings: LoopSettings,
) -> None:
    await run.emit(
        "tool.called",
        {"call_id": call.call_id, "name": call.name, "arguments": call.arguments},
    )
    await settings.pause(settings.window)
    pending = await run.drain()  # injection point 1: before the tool runs
    if pending:
        await run.emit("tool.skipped", {"call_id": call.call_id})
        items.append(_tool_output(call, SKIPPED_OUTPUT))
        await _inject(run, items, pending, "before_tool")
        return
    await settings.pause(settings.tool_delay)
    output = tools.execute_tool(call.name, call.arguments)
    await run.emit("tool.result", {"call_id": call.call_id, "output": output})
    items.append(_tool_output(call, output))
    pending = await run.drain()  # injection point 2: after the tool, with its result
    await _inject(run, items, pending, "after_tool")


async def _inject(
    run: Run, items: list[Item], pending: list[Correction], point: Point
) -> None:
    now = run.clock()
    for correction in pending:
        items.append({"role": "user", "content": correction.text})
        waited_ms = round((now - correction.accepted_at) * 1000)
        await run.emit(
            "user.message.injected",
            {"id": correction.id, "point": point, "waited_ms": waited_ms},
        )


def _tool_output(call: ToolCall, output: str) -> Item:
    return {"type": "function_call_output", "call_id": call.call_id, "output": output}

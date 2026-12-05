"""Runs of this process, and the background tasks that drive them."""

import asyncio
import uuid

from agent_steer_demo.loop import LoopSettings, Model, run_agent
from agent_steer_demo.runs import Run
from agent_steer_demo.tools import FileTools


class RunRegistry:
    def __init__(self, model: Model, tools: FileTools, settings: LoopSettings) -> None:
        self.model = model
        self.tools = tools
        self.settings = settings
        self.runs: dict[str, Run] = {}
        self.background: set[asyncio.Task[None]] = set()

    def start(self, task: str) -> Run:
        """Create a run and drive its loop in the background."""
        run = Run(uuid.uuid4().hex)
        self.runs[run.id] = run
        job = asyncio.create_task(
            _drive(run, self.model, self.tools, task, self.settings)
        )
        self.background.add(job)  # keep a reference, or the task may be collected
        job.add_done_callback(self.background.discard)
        return run

    def find(self, run_id: str) -> Run | None:
        return self.runs.get(run_id)


async def _drive(
    run: Run, model: Model, tools: FileTools, task: str, settings: LoopSettings
) -> None:
    try:
        await run_agent(run, model, tools, task, settings)
    except Exception as error:  # noqa: BLE001 - any failure must close the run
        await run.fail(f"{type(error).__name__}: {error}")

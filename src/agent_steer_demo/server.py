"""App factories for uvicorn: `fake_app` needs no API key, `openai_app` uses the model."""

import json
import os

from fastapi import FastAPI
from openai import AsyncOpenAI

from agent_steer_demo.app import create_app
from agent_steer_demo.loop import Item, LoopSettings, ModelReply, ToolCall
from agent_steer_demo.openai_model import OpenAIModel
from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools

# The order the real model follows: services/ first, legacy/ only when told.
SCRIPT = ["services/http.py", "legacy/http_client.py"]
ANSWER = "TIMEOUT = 5 in legacy/http_client.py: change 5 to 30."


class ScriptedModel:
    """Reads the files in SCRIPT, then answers. Ignores corrections: a UI check only."""

    async def respond(self, items: list[Item]) -> ModelReply:
        done = sum(1 for item in items if item.get("type") == "function_call_output")
        if done < len(SCRIPT):
            return _read(f"call_{done + 1}", SCRIPT[done])
        message: Item = {"type": "message", "role": "assistant", "content": ANSWER}
        return ModelReply([message], None, ANSWER)


def _read(call_id: str, path: str) -> ModelReply:
    arguments = json.dumps({"path": path})
    item: Item = {
        "type": "function_call",
        "call_id": call_id,
        "name": "read_file",
        "arguments": arguments,
    }
    return ModelReply([item], ToolCall(call_id, "read_file", arguments))


def fake_app() -> FastAPI:
    tools = FileTools.from_directory(DEMO_REPO_DIR)
    return create_app(ScriptedModel(), tools, LoopSettings())


def openai_app() -> FastAPI:
    model = OpenAIModel(
        AsyncOpenAI(),  # reads OPENAI_API_KEY from the environment
        os.environ.get("OPENAI_MODEL", "gpt-5-mini"),
        max_output_tokens=2000,
    )
    return create_app(model, FileTools.from_directory(DEMO_REPO_DIR), LoopSettings())

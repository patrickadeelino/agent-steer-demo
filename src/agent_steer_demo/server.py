"""App factory for uvicorn: `openai_app` uses the model named in `.env`."""

import os

from fastapi import FastAPI
from openai import AsyncOpenAI

from agent_steer_demo.app import create_app
from agent_steer_demo.loop import LoopSettings
from agent_steer_demo.openai_model import OpenAIModel
from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools


def openai_app() -> FastAPI:
    model = OpenAIModel(
        AsyncOpenAI(),  # reads OPENAI_API_KEY from the environment
        os.environ.get("OPENAI_MODEL", "gpt-5-mini"),
        max_output_tokens=2000,
    )
    return create_app(model, FileTools.from_directory(DEMO_REPO_DIR), LoopSettings())

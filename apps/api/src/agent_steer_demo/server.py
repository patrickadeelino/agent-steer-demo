"""App factory for uvicorn: `make_app` uses the model named by MODEL in `.env`."""

import os

from fastapi import FastAPI

from agent_steer_demo.app import create_app
from agent_steer_demo.litellm_model import LiteLLMModel
from agent_steer_demo.loop import LoopSettings
from agent_steer_demo.tools import DEMO_REPO_DIR, FileTools

DEFAULT_MODEL = "openai/gpt-5-mini"


def make_app() -> FastAPI:
    model = LiteLLMModel(
        os.environ.get("MODEL", DEFAULT_MODEL),  # LiteLLM reads the provider's key
        max_output_tokens=2000,
    )
    return create_app(model, FileTools.from_directory(DEMO_REPO_DIR), LoopSettings())

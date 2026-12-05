# agent-steer-demo

A demo of how to talk to an agent while it works: events stream down over SSE,
corrections go up over POST and enter the turn in progress. No WebSocket.

![Animated diagram of the demo: the task and a correction go up over POST, the
events come down over SSE, and the correction enters the agent loop before the
tool runs, so the tool is skipped.](docs/where-a-correction-enters.gif)

Work in progress.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and an API key for one model provider.

    cp .env.example .env   # set MODEL and that provider's key
    uv sync

The loop talks to the model through [LiteLLM](https://docs.litellm.ai/), in the
OpenAI Responses API format. `MODEL` names the provider and the model:

| Provider | `MODEL` | Key |
|---|---|---|
| OpenAI (default) | `openai/gpt-5-mini` | `OPENAI_API_KEY` |
| Z.ai | `zai/glm-5.1` | `ZAI_API_KEY` |

These two were checked with real runs on 2026-12-05: the correction changes the
route both before and after the tool. Other LiteLLM providers may work, but have
not been checked.

Every run calls the provider's API, which costs money. Set a budget limit before
running it. The agent only sees fake data. OpenAI stores responses for 30 days
(`store` left at its default).

## Run

    uv run --env-file .env uvicorn --factory agent_steer_demo.server:make_app

Then open http://127.0.0.1:8000.

## Checks

    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run pytest

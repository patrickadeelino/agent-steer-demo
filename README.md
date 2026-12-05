# agent-steer-demo

A demo of how to talk to an agent while it works: events stream down over SSE,
corrections go up over POST and enter the turn in progress. No WebSocket.

![Animated diagram of the demo: the task and a correction go up over POST, the
events come down over SSE, and the correction enters the agent loop before the
tool runs, so the tool is skipped.](docs/where-a-correction-enters.gif)

Work in progress.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and an OpenAI API key.

    cp .env.example .env   # fill in OPENAI_API_KEY
    uv sync

The demo calls the OpenAI API, which costs money. Set a budget limit on your
OpenAI project before running it. The agent only sees fake data. Responses are
stored by OpenAI for 30 days (`store` left at its default).

## Run

With the real model (reads `OPENAI_API_KEY` and `OPENAI_MODEL` from `.env`):

    uv run --env-file .env uvicorn --factory agent_steer_demo.server:openai_app

Without an API key, with a scripted model that reads two files and answers (it
ignores what a correction says, but the loop still skips the tool):

    uv run uvicorn --factory agent_steer_demo.server:fake_app

Then open http://127.0.0.1:8000.

## Checks

    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run pytest

# agent-steer-demo

A demo of how to talk to an agent while it works: events stream down over SSE,
corrections go up over POST and enter the turn in progress. No WebSocket.

Work in progress. The design is in [docs/desenho-do-demo.md](docs/desenho-do-demo.md)
(Portuguese).

## Setup

Requires [uv](https://docs.astral.sh/uv/) and an OpenAI API key.

    cp .env.example .env   # fill in OPENAI_API_KEY
    uv sync

The demo calls the OpenAI API, which costs money. Set a budget limit on your
OpenAI project before running it. The agent only sees fake data. Responses are
stored by OpenAI for 30 days (`store` left at its default).

## Checks

    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run pytest

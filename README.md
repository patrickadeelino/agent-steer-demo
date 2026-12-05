# agent-steer-demo

A demo of how to talk to an agent while it works: events stream down over SSE,
corrections go up over POST and enter the turn in progress. No WebSocket.

![Animated diagram of the demo: the task and a correction go up over POST, the
events come down over SSE, and the correction enters the agent loop before the
tool runs, so the tool is skipped.](docs/where-a-correction-enters.gif)

Work in progress.

## Run

Requires Docker and an API key for one model provider.

    cp .env.example .env   # set MODEL and that provider's key
    docker compose up

Then open http://localhost:8090 (set `AGENT_STEER_PORT` to change the port).

Two containers: `api` (FastAPI and the agent loop, the only one that sees `.env`)
and `web` (the Vue page, served by nginx, which forwards `/runs` to the API and
passes the SSE stream through unbuffered).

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

## Layout

    apps/api/   Python 3.14, FastAPI, the hand-written loop (src/), tests/, demo_repo/
    apps/web/   Vue 3 + Vite. The protocol lives in plain modules: api.js (POSTs),
                stream.js (EventSource), runView.js (events to screen state)

## Development without Docker

Requires [uv](https://docs.astral.sh/uv/) and Node.js 22 or later.

    cd apps/api && uv run --env-file ../../.env uvicorn --factory agent_steer_demo.server:make_app
    cd apps/web && npm install && npm run dev   # proxies /runs to port 8000

## Checks

    cd apps/api
    uv run ruff format --check .
    uv run ruff check .
    uv run mypy
    uv run pytest

    cd apps/web
    npm test
    npm run build

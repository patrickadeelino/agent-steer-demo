# agent-steer-demo

[![Checks](https://github.com/patrickadeelino/agent-steer-demo/actions/workflows/checks.yml/badge.svg)](https://github.com/patrickadeelino/agent-steer-demo/actions/workflows/checks.yml)

A demo of how to talk to an agent while it works: events stream down over SSE,
corrections go up over POST and enter the turn in progress. No WebSocket.

Companion repository for the article [How do you correct an agent while it's working?](https://www.patrickadelino.com.br/en/articles/comando-ou-fluxo/introduction/)).

![Animated diagram of the demo: the task and a correction go up over POST, the
events come down over SSE, and the correction enters the agent loop before the
tool runs, so the tool is skipped.](docs/where-a-correction-enters.gif)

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

## Try it

The page opens with a task filled in: find where the HTTP timeout is configured
in a small fake repository. Press **Start**. While the agent's first tool call
waits, type a correction such as
`the timeout that bites us is in the nightly jobs: look at legacy/` and press
**Steer**.

The correction is queued, enters the loop before the tool runs, and the agent
skips that call and goes to `legacy/`. The side panel shows every POST the page
sent and every SSE event it received. Two buttons there exercise the protocol:

- **Resend last (same id)** posts the last correction again. The server answers
  202 and does not queue it twice.
- **Drop the connection** closes the SSE stream. The browser reconnects with
  `Last-Event-ID` and gets only the events it missed.

![The chat page after a real run: the root list_files call is skipped, the
correction enters at before_tool after 1337 ms in the inbox, and the agent
reads legacy/. The side panel shows the POST sent and the SSE stream.](docs/try-it.png)

## How it works

Four routes, in [app.py](apps/api/src/agent_steer_demo/app.py):

| Route | Does |
|---|---|
| `POST /runs` | starts a run with a task and returns its id |
| `GET /runs/{id}/events` | the run's events, as an SSE stream |
| `POST /runs/{id}/messages` | queues a correction: 202, or 409 once the run is over |
| `POST /runs/{id}/drop-streams` | demo only: closes the open streams, to show the resume |

**The inbox.** A correction does not go straight to the model.
`POST /runs/{id}/messages` puts it in the run's inbox
([runs.py](apps/api/src/agent_steer_demo/runs.py)) and emits
`user.message.accepted`. The client generates the message id, so a retry after a
lost response is safe: an id already accepted gets 202 again and is not queued
twice.

**The steer points.** The hand-written loop
([loop.py](apps/api/src/agent_steer_demo/loop.py)) reads the inbox at three
points of a turn. At each one it emits `user.message.injected`, with the point
and how long the correction waited:

- `before_tool`: the model asked for a tool that has not run yet. The call is
  skipped (`tool.skipped`); the model gets a "skipped" output for it, then the
  correction.
- `after_tool`: the tool ran. The model gets its result and the correction
  together.
- `end_of_turn`: the model answered. Instead of closing the run, the correction
  starts another turn.

A correction that arrives while the model is generating waits for the next
point. If a run stops on the step limit or on an error, `run.completed` lists the
corrections nobody read.

**The stream.** Events have increasing ids. The server sends `retry: 1000`, and
a browser that reconnects sends `Last-Event-ID`, so the stream resumes where it
stopped. Runs live in memory, in one process: a restart loses them.

**Why no WebSocket.** The client only sends commands (start a run, send a
correction), and each command gets its own answer. Only the server sends a
stream. A command fits a POST, and a one-way stream fits SSE. WebSocket would pay
off if the client also had to send a stream, such as audio.

**What is slowed down.** To give you time to type, the loop waits 2 s between a
tool request and its run, and each tool takes 1 s (`LoopSettings` in
`loop.py`). The tools only read a fake repository (`apps/api/demo_repo/`).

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

## License

MIT

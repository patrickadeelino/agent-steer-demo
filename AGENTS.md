# agent-steer-demo

Demo of the SSE + POST pattern for talking to a running agent: a hand-written
loop in the OpenAI Responses API format, sent through LiteLLM (verified with
OpenAI and Z.ai), where corrections sent by `POST /runs/{id}/messages` enter the
turn in progress (steer) and events go down over SSE. Two apps, one container
each: `apps/api` (Python) and `apps/web` (Vue + Vite, served by nginx).

## Always

- Show each change in the conversation first; edit files only after the user confirms.
- Never commit or push unless asked.
- Docs, code, comments and tests are in English.
- Before calling a change done, run the checks of each app you touched:
  - in `apps/api`: `uv run ruff format --check .`, `uv run ruff check .`,
    `uv run mypy`, `uv run pytest`;
  - in `apps/web`: `npm test`, `npm run build`.
- When a check fails on code you wrote, say so before moving on: which check,
  which rule or test, and what you changed to fix it. Never fix silently.
  For `ruff format`, one line saying which files it reformatted is enough.
- Never read, print or commit `.env`.
- This repository is public: no personal data, no interview material, no company
  names or data. Every repository, file and value the agent sees is fake.
- Tests never call the real model (see the testing playbook).

## Playbooks

| When you are… | Read |
|---|---|
| Writing or changing Python code | [docs/playbooks/python-code.md](docs/playbooks/python-code.md) |
| Writing or changing tests | [docs/playbooks/testing.md](docs/playbooks/testing.md) |
| Writing or changing the page | [docs/playbooks/web-code.md](docs/playbooks/web-code.md) |

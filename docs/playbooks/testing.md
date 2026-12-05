# Testing

## Where tests go

- Python tests live in `apps/api/tests/`. Unit tests mirror
  `src/agent_steer_demo/` path by path:
  `src/agent_steer_demo/runs.py` → `tests/unit/test_runs.py`.
  Keep every folder level; do not flatten.
- One test file per module, created in the same change as the module.
  No test file without a module.
- No `__init__.py` under `tests/` (pytest runs with `--import-mode=importlib`).
- Integration tests (`tests/integration/`) go by flow, not by module, e.g.
  `POST /runs` → SSE → `POST /runs/{id}/messages` → `run.completed`.
- Page tests live next to the module they test (`apps/web/src/runView.js` →
  `runView.test.js`) and run with `node --test`, without a browser. Test the
  plain modules; components only draw their state.

## What a test may touch

- Never the network or a model provider. The loop reaches the model only through one
  interface it receives; tests pass a scripted fake that records every `input`
  list it was given.
- Never wait for real time. The decision window and any tool delay are
  parameters; tests set them to zero or drive them with events, never `sleep`.
- Runs against the real model are evals, not tests: they cost money and live
  outside `tests/`.

## How to choose cases

- Walk every moment a correction can arrive: before the first model call, during
  the decision window, during the tool, during a model call, at the end of the
  turn while the lock is held, and after `run.completed`.
- Walk the HTTP edges: unknown run, a repeated message `id` while the run is
  active and after it ended, `Last-Event-ID` absent, in the middle, and past the
  last event.
- Assert the exact value: the exact order of items in the input list, the exact
  event sequence with its ids, the exact status code. Never just "no exception"
  or the type.
- Rejecting versus normalizing an input is a design decision: confirm it with the
  user before a test fixes it.

## How to write them

- Name the observed behavior: `test_<what>_<when>`,
  e.g. `test_post_message_returns_409_when_run_completed`.
- Use `pytest.mark.parametrize` for input variants instead of copying tests.
- No placeholder tests and no tests that only raise coverage.
- Ruff limits apply to tests too (complexity 6).

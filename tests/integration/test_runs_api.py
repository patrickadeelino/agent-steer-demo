import asyncio
import json
import threading
from collections.abc import Iterator

import pytest
from starlette.testclient import TestClient

from agent_steer_demo.app import create_app
from agent_steer_demo.loop import Item, LoopSettings, ModelReply, ToolCall
from agent_steer_demo.tools import FileTools

TOOLS = FileTools(
    {"legacy/http_client.py": "TIMEOUT = 5\n", "services/http.py": "X = 10\n"}
)
READ_SERVICES = ModelReply(
    [
        {
            "type": "function_call",
            "call_id": "c1",
            "name": "read_file",
            "arguments": '{"path": "services/http.py"}',
        }
    ],
    ToolCall("c1", "read_file", '{"path": "services/http.py"}'),
)
DONE = ModelReply(
    [{"type": "message", "role": "assistant", "content": "done"}], None, "done"
)


class ScriptedModel:
    def __init__(self, replies: list[ModelReply]) -> None:
        self.replies = iter(replies)

    async def respond(self, items: list[Item]) -> ModelReply:
        return next(self.replies)


class FailingModel:
    async def respond(self, items: list[Item]) -> ModelReply:
        raise RuntimeError("boom")


class Gate:
    """Holds every loop pause until the test opens it (the app runs in another thread)."""

    def __init__(self) -> None:
        self.opened = threading.Event()

    async def __call__(self, delay: float) -> None:
        await asyncio.to_thread(self.opened.wait, 1.0)


def make_client(model: ScriptedModel | FailingModel, gate: Gate) -> TestClient:
    settings = LoopSettings(window=0, tool_delay=0, max_steps=4, pause=gate)
    return TestClient(create_app(model, TOOLS, settings))


def read_events(
    client: TestClient, run_id: str, last_event_id: str | None = None
) -> list[tuple[int, str, dict[str, object]]]:
    headers = {} if last_event_id is None else {"Last-Event-ID": last_event_id}
    with client.stream("GET", f"/runs/{run_id}/events", headers=headers) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    events = []
    for block in body.split("\n\n"):
        fields = dict(
            line.split(": ", 1)
            for line in block.splitlines()
            if not line.startswith(":")
        )
        if "event" in fields:  # skip the block that only carries `retry`
            events.append(
                (int(fields["id"]), fields["event"], json.loads(fields["data"]))
            )
    return events


@pytest.fixture
def gate() -> Iterator[Gate]:
    gate = Gate()
    yield gate
    gate.opened.set()  # never leave a loop blocked after a test


def test_correction_posted_during_window_is_injected_before_tool(gate: Gate) -> None:
    with make_client(ScriptedModel([READ_SERVICES, DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        posted = client.post(
            f"/runs/{run_id}/messages", json={"id": "m1", "text": "look at legacy/"}
        )
        gate.opened.set()
        events = read_events(client, run_id)

    names = [name for _, name, _ in events]
    assert posted.status_code == 202
    assert [name for name in names if name != "user.message.accepted"] == [
        "run.started",
        "tool.called",
        "tool.skipped",
        "user.message.injected",
        "model.message",
        "run.completed",
    ]
    assert names.index("user.message.accepted") < names.index("tool.skipped")
    assert events[names.index("user.message.injected")][2]["point"] == "before_tool"


def test_message_after_completion_is_409_unless_id_was_accepted(gate: Gate) -> None:
    with make_client(ScriptedModel([READ_SERVICES, DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        client.post(
            f"/runs/{run_id}/messages", json={"id": "m1", "text": "look at legacy/"}
        )
        gate.opened.set()
        read_events(client, run_id)
        retried = client.post(
            f"/runs/{run_id}/messages", json={"id": "m1", "text": "x"}
        )
        late = client.post(f"/runs/{run_id}/messages", json={"id": "m2", "text": "x"})

    assert (retried.status_code, late.status_code) == (202, 409)


def test_last_event_id_header_resumes_after_that_event(gate: Gate) -> None:
    gate.opened.set()
    with make_client(ScriptedModel([READ_SERVICES, DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        everything = read_events(client, run_id)
        resumed = read_events(client, run_id, last_event_id="2")

    assert resumed == everything[2:]


@pytest.mark.parametrize("last_event_id", ["abc", "-1"])
def test_invalid_last_event_id_is_422(gate: Gate, last_event_id: str) -> None:
    gate.opened.set()
    with make_client(ScriptedModel([DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        response = client.get(
            f"/runs/{run_id}/events", headers={"Last-Event-ID": last_event_id}
        )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/runs/missing/events"),
        ("POST", "/runs/missing/messages"),
        ("POST", "/runs/missing/drop-streams"),
    ],
)
def test_unknown_run_is_404(gate: Gate, method: str, path: str) -> None:
    with make_client(ScriptedModel([]), gate) as client:
        response = client.request(method, path, json={"id": "m1", "text": "x"})

    assert response.status_code == 404


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/runs", {"task": ""}),
        ("/runs/{run_id}/messages", {"id": "", "text": "x"}),
        ("/runs/{run_id}/messages", {"id": "m1", "text": ""}),
    ],
)
def test_empty_fields_are_422(gate: Gate, path: str, body: dict[str, str]) -> None:
    gate.opened.set()
    with make_client(ScriptedModel([READ_SERVICES, DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        response = client.post(path.format(run_id=run_id), json=body)

    assert response.status_code == 422


def test_failing_model_closes_run_with_error(gate: Gate) -> None:
    gate.opened.set()
    with make_client(FailingModel(), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        events = read_events(client, run_id)

    assert events[-1][1:] == (
        "run.completed",
        {"status": "failed", "error": "RuntimeError: boom"},
    )


def test_root_serves_the_page(gate: Gate) -> None:
    with make_client(ScriptedModel([]), gate) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "new EventSource(" in response.text


def test_stream_starts_with_retry_field(gate: Gate) -> None:
    gate.opened.set()
    with make_client(ScriptedModel([DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        with client.stream("GET", f"/runs/{run_id}/events") as response:
            body = "".join(response.iter_text())

    assert body.startswith("retry: 1000\n\n")


def test_drop_streams_is_204_and_the_run_still_completes(gate: Gate) -> None:
    with make_client(ScriptedModel([READ_SERVICES, DONE]), gate) as client:
        run_id = client.post("/runs", json={"task": "find the timeout"}).json()[
            "run_id"
        ]
        dropped = client.post(f"/runs/{run_id}/drop-streams")
        gate.opened.set()
        events = read_events(client, run_id)

    assert dropped.status_code == 204
    assert events[-1][1:] == ("run.completed", {"status": "completed"})

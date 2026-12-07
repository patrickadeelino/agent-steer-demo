import assert from "node:assert/strict";
import { test } from "node:test";
import { addCommand, applyEvent, commandFor, emptyView, setStatus } from "./runView.js";

const STARTED = { id: 1, type: "run.started", data: { task: "find the timeout", window_ms: 2000, tool_ms: 1000 } };
const CALLED = { id: 2, type: "tool.called", data: { call_id: "c1", name: "list_files", arguments: '{"dir": ""}' } };

function viewAfter(...events) {
  const view = emptyView();
  for (const event of events) applyEvent(view, event);
  return view;
}

test("a skipped tool keeps its row, struck through, with the window marked skipped", () => {
  const view = viewAfter(
    STARTED,
    CALLED,
    { id: 3, type: "user.message.accepted", data: { id: "m1", text: "look at legacy/" } },
    { id: 4, type: "tool.skipped", data: { call_id: "c1" } },
    { id: 5, type: "user.message.injected", data: { id: "m1", point: "before_tool", waited_ms: 2001 } },
  );

  assert.deepEqual(view.rows.map((row) => [row.id, row.kind]), [[1, "task"], [2, "tool"], [5, "user"]]);
  const tool = view.rows[1];
  assert.equal(tool.skipped, true);
  assert.deepEqual(tool.bars, [{ label: "decision window", kind: "window", ms: 2000, state: "skipped" }]);
  assert.equal(tool.meta, "not executed: a correction arrived before it ran");
  assert.deepEqual(view.rows[2], {
    id: 5,
    kind: "user",
    title: "look at legacy/",
    meta: "waited 2001 ms in the inbox · id m1",
    point: "before_tool",
  });
  assert.equal(view.commands[0].state, "entered the loop at before_tool after 2001 ms");
});

test("a tool result clears the window and adds the tool bar and output", () => {
  const view = viewAfter(STARTED, CALLED, { id: 3, type: "tool.result", data: { call_id: "c1", output: "legacy/\nservices/" } });

  const tool = view.rows[1];
  assert.deepEqual(tool.bars.map((bar) => [bar.label, bar.ms, bar.state]), [
    ["decision window", 2000, "clear"],
    ["tool", 1000, "done"],
  ]);
  assert.equal(tool.output, "legacy/\nservices/");
  assert.equal(tool.meta, "executed · result #3");
});

test("waiting shows after a tool and hides on the next call or the end", () => {
  assert.equal(viewAfter(STARTED).waiting, true);
  assert.equal(viewAfter(STARTED, CALLED).waiting, false);
  const ended = viewAfter(STARTED, { id: 2, type: "run.completed", data: { status: "completed" } });
  assert.equal(ended.waiting, false);
  assert.equal(ended.status, "completed");
  assert.deepEqual(ended.rows[1], { id: 2, kind: "end", title: "Run completed", meta: "the client closes the EventSource" });
});

test("a correction is queued from accepted until it enters the loop or the run ends", () => {
  const accepted = { id: 2, type: "user.message.accepted", data: { id: "m1", text: "look at legacy/" } };
  const injected = { id: 3, type: "user.message.injected", data: { id: "m1", point: "after_tool", waited_ms: 500 } };
  const ended = { id: 3, type: "run.completed", data: { status: "max_steps", unread: ["m1"] } };

  assert.deepEqual(viewAfter(STARTED, accepted).queued, [{ id: "m1", text: "look at legacy/" }]);
  assert.deepEqual(viewAfter(STARTED, accepted, injected).queued, []);
  assert.deepEqual(viewAfter(STARTED, accepted, ended).queued, []);
});

test("a failed run shows its error", () => {
  const view = viewAfter({ id: 1, type: "run.completed", data: { status: "failed", error: "RuntimeError: boom" } });

  assert.equal(view.rows[0].meta, "error: RuntimeError: boom");
});

test("the wire keeps each event as text/event-stream and the counters follow it", () => {
  const view = viewAfter(STARTED, CALLED);

  assert.equal(view.wire[0], `id: 1\nevent: run.started\ndata: ${JSON.stringify(STARTED.data)}\n\n`);
  assert.deepEqual([view.received, view.lastId], [2, 2]);
});

test("the stream and the POST share one card per correction id; a resend gets its own", () => {
  const view = emptyView();
  const posted = commandFor(view, "m1", "look at legacy/");
  setStatus(posted, 202);
  applyEvent(view, { id: 1, type: "user.message.accepted", data: { id: "m1", text: "look at legacy/" } });
  const resent = addCommand(view, "m1", "look at legacy/", true);
  setStatus(resent, 409);

  assert.equal(view.commands.length, 2);
  assert.deepEqual([view.commands[1].status, view.commands[1].state], ["202 Accepted", "accepted · waiting in the inbox"]);
  assert.deepEqual([resent.status, resent.conflict, resent.code], ["409 Conflict", true, 409]);
});

test("a correction seen first on the stream gets 202 from the event", () => {
  const view = viewAfter({ id: 1, type: "user.message.accepted", data: { id: "m2", text: "check services/" } });

  assert.deepEqual([view.commands[0].text, view.commands[0].status], ["check services/", "202 Accepted"]);
});

test("a status that is not a code is shown as text and keeps the last code", () => {
  const command = addCommand(emptyView(), "m1", "x", false);
  setStatus(command, "sending…");

  assert.deepEqual([command.status, command.code], ["sending…", null]);
});

test("events about an unknown call are ignored", () => {
  const view = viewAfter(STARTED, { id: 2, type: "tool.skipped", data: { call_id: "nope" } }, { id: 3, type: "tool.result", data: { call_id: "nope", output: "" } });

  assert.equal(view.rows.length, 1);
});

import assert from "node:assert/strict";
import { test } from "node:test";
import { EVENT_TYPES, openStream } from "./stream.js";

class FakeEventSource {
  static CLOSED = 2;

  constructor(url) {
    this.url = url;
    this.listeners = new Map();
    this.readyState = 1;
    FakeEventSource.last = this;
  }

  addEventListener(type, listener) {
    this.listeners.set(type, listener);
  }

  close() {
    this.readyState = FakeEventSource.CLOSED;
  }

  emit(type, id, data) {
    this.listeners.get(type)({ type, lastEventId: String(id), data: JSON.stringify(data) });
  }
}

function open() {
  const seen = { events: [], opens: [], lost: 0, gone: 0 };
  openStream(
    "r1",
    {
      onEvent: (event) => seen.events.push(event),
      onOpen: (reconnected) => seen.opens.push(reconnected),
      onLost: () => (seen.lost += 1),
      onGone: () => (seen.gone += 1),
    },
    FakeEventSource,
  );
  return { source: FakeEventSource.last, seen };
}

test("listens to every named event type on the run's stream", () => {
  const { source } = open();

  assert.equal(source.url, "/runs/r1/events");
  assert.deepEqual([...source.listeners.keys()], EVENT_TYPES);
});

test("parses id and data, and closes on run.completed", () => {
  const { source, seen } = open();
  source.emit("tool.called", 2, { name: "list_files" });
  source.emit("run.completed", 3, { status: "completed" });

  assert.deepEqual(seen.events, [
    { id: 2, type: "tool.called", data: { name: "list_files" } },
    { id: 3, type: "run.completed", data: { status: "completed" } },
  ]);
  assert.equal(source.readyState, FakeEventSource.CLOSED);
});

test("a second open is a reconnection", () => {
  const { source, seen } = open();
  source.onopen();
  source.onopen();

  assert.deepEqual(seen.opens, [false, true]);
});

test("an error while open means reconnecting; closed with no event means the run is gone", () => {
  const { source, seen } = open();
  source.onerror();
  source.close();
  source.onerror();

  assert.deepEqual([seen.lost, seen.gone], [1, 1]);
});

test("closed after events is not reported as gone", () => {
  const { source, seen } = open();
  source.emit("run.completed", 1, { status: "completed" });
  source.onerror();

  assert.equal(seen.gone, 0);
});

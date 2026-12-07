// What the page shows, built from the events in order. No DOM here: the
// components only draw this state, and the tests drive it without a browser.

const WAITING_AFTER = new Set(["run.started", "tool.result", "tool.skipped", "user.message.injected"]);
const WAITING_ENDS = new Set(["tool.called", "model.message", "run.completed"]);
const STATUS_LABELS = { 202: "202 Accepted", 409: "409 Conflict" };

export function emptyView() {
  return {
    rows: [], // the timeline, one row per event that shows up there
    commands: [], // newest first: one card per correction id, plus one per resend
    wire: [], // the raw text/event-stream, one block per event
    queued: [], // corrections the server accepted that have not entered the loop yet
    waiting: false,
    durations: { window_ms: 2000, tool_ms: 1000 }, // replaced by run.started
    task: null,
    status: null,
    lastId: 0,
    received: 0,
  };
}

export function applyEvent(view, event) {
  view.lastId = event.id;
  view.received += 1;
  view.wire.push(`id: ${event.id}\nevent: ${event.type}\ndata: ${JSON.stringify(event.data)}\n\n`);
  if (WAITING_AFTER.has(event.type)) view.waiting = true;
  if (WAITING_ENDS.has(event.type)) view.waiting = false;
  ON_EVENT[event.type]?.(view, event);
}

export function addCommand(view, id, text, resent) {
  view.commands.unshift({ key: `${id}-${view.commands.length}`, id, text, resent, code: null, status: "", conflict: false, state: "" });
  return view.commands[0]; // the stored one, so later changes reach the page
}

// One card per correction id, whether the POST or the stream saw it first.
export function commandFor(view, id, text) {
  return view.commands.find((command) => command.id === id && !command.resent) ?? addCommand(view, id, text, false);
}

export function setStatus(command, code) {
  command.status = STATUS_LABELS[code] ?? String(code);
  command.conflict = code === 409;
  if (typeof code === "number") command.code = code;
}

function row(id, kind, title, meta) {
  return { id, kind, title, meta };
}

function bar(label, kind, ms, state = "") {
  return { label, kind, ms, state };
}

function toolRow(view, callId) {
  return view.rows.find((item) => item.callId === callId);
}

const ON_EVENT = {
  "run.started"(view, { id, data }) {
    view.durations = { window_ms: data.window_ms, tool_ms: data.tool_ms };
    view.task = data.task;
    view.rows.push(row(id, "task", data.task, "POST /runs"));
  },
  "tool.called"(view, { id, data }) {
    view.rows.push({
      ...row(id, "tool", `${data.name}(${data.arguments})`, "requested by the model"),
      callId: data.call_id,
      bars: [bar("decision window", "window", view.durations.window_ms)],
      output: null,
      skipped: false,
    });
  },
  "tool.skipped"(view, { data }) {
    const tool = toolRow(view, data.call_id);
    if (!tool) return;
    tool.skipped = true;
    tool.bars[0].state = "skipped";
    tool.meta = "not executed: a correction arrived before it ran";
  },
  "tool.result"(view, { id, data }) {
    const tool = toolRow(view, data.call_id);
    if (!tool) return;
    tool.bars[0].state = "clear";
    tool.bars.push(bar("tool", "tool", view.durations.tool_ms, "done"));
    tool.output = data.output;
    tool.meta = `executed · result #${id}`;
  },
  "user.message.accepted"(view, { data }) {
    const command = commandFor(view, data.id, data.text);
    if (command.code === null) setStatus(command, 202);
    command.state = "accepted · waiting in the inbox";
    if (!view.queued.some((item) => item.id === data.id)) view.queued.push({ id: data.id, text: data.text });
  },
  "user.message.injected"(view, { id, data }) {
    view.queued = view.queued.filter((item) => item.id !== data.id);
    const command = view.commands.find((item) => item.id === data.id && !item.resent);
    const meta = `waited ${data.waited_ms} ms in the inbox · id ${data.id.slice(0, 8)}`;
    view.rows.push({ ...row(id, "user", command?.text ?? data.id, meta), point: data.point });
    if (command) command.state = `entered the loop at ${data.point} after ${data.waited_ms} ms`;
  },
  "model.message"(view, { id, data }) {
    view.rows.push(row(id, "model", data.text, "final answer of this turn"));
  },
  "run.completed"(view, { id, data }) {
    view.queued = []; // what never entered the loop comes back as `unread`
    const detail = data.error ? `error: ${data.error}` : "the client closes the EventSource";
    view.rows.push(row(id, "end", `Run ${data.status}`, detail));
    view.status = data.status;
  },
};

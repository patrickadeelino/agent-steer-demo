// One run on the page: opens the stream, sends the commands and keeps the state
// the components draw. A reload keeps the run: ?run=<id> replays every event.

import { reactive } from "vue";
import { createRun, dropStreams, sendMessage } from "./api.js";
import { addCommand, applyEvent, commandFor, emptyView, setStatus } from "./runView.js";
import { openStream } from "./stream.js";

export function useRun() {
  const state = reactive({
    runId: null,
    over: false,
    view: emptyView(),
    pill: { kind: "", text: "no run" },
    reconnects: 0,
    lastMessage: null,
  });
  let stream = null;

  function setPill(kind, text) {
    state.pill = { kind, text };
  }

  function finish(status) {
    state.over = true;
    state.view.waiting = false;
    setPill("", `run ${status}`);
  }

  function openRun(id) {
    stream?.close();
    Object.assign(state, { runId: id, over: false, view: emptyView(), reconnects: 0, lastMessage: null });
    stream = openStream(id, {
      onEvent(event) {
        applyEvent(state.view, event);
        if (event.type === "run.completed") finish(event.data.status);
      },
      onOpen(reconnected) {
        if (reconnected) {
          state.reconnects += 1;
          state.view.wire.push(`: reconnected (Last-Event-ID: ${state.view.lastId})\n\n`);
        }
        setPill("live", "connected");
      },
      onLost() {
        setPill("lost", "connection lost · reconnecting");
      },
      onGone() {
        finish("not found");
        setPill("lost", "run not found: runs live in the server's memory");
        history.replaceState(null, "", location.pathname);
      },
    });
  }

  async function start(task) {
    const { status, runId } = await createRun(task);
    if (!runId) {
      setPill("lost", `POST /runs → ${status}`);
      return;
    }
    history.replaceState(null, "", `?run=${runId}`); // a reload reopens this run
    openRun(runId);
  }

  async function post(message, resent) {
    const command = resent ? addCommand(state.view, message.id, message.text, true) : commandFor(state.view, message.id, message.text);
    setStatus(command, "sending…");
    const status = await sendMessage(state.runId, message);
    setStatus(command, status);
    if (resent && status === 202) command.state = "same id: not queued twice";
    if (status === 409) command.state = "the run is over";
  }

  function send(text) {
    if (!text || !state.runId) return;
    state.lastMessage = { id: crypto.randomUUID(), text }; // the client owns the id
    post(state.lastMessage, false);
  }

  function resend() {
    if (state.lastMessage) post(state.lastMessage, true);
  }

  function drop() {
    dropStreams(state.runId);
  }

  const saved = new URLSearchParams(location.search).get("run");
  if (saved) openRun(saved);

  return { state, start, send, resend, drop };
}

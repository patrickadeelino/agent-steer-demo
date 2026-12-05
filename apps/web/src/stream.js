// The stream comes down over SSE. EventSource reconnects by itself and sends
// Last-Event-ID, so the server replays only what was missed.

// Named SSE events do not reach onmessage: each type needs its own listener.
export const EVENT_TYPES = [
  "run.started",
  "model.message",
  "tool.called",
  "tool.skipped",
  "tool.result",
  "user.message.accepted",
  "user.message.injected",
  "run.completed",
];

/**
 * Opens the event stream of a run.
 * handlers.onEvent({id, type, data}); onOpen(reconnected); onLost(); onGone().
 */
export function openStream(runId, handlers, EventSourceClass = globalThis.EventSource) {
  const source = new EventSourceClass(`/runs/${runId}/events`);
  let opened = false;
  let received = 0;

  const onEvent = (message) => {
    received += 1;
    const event = {
      id: Number(message.lastEventId),
      type: message.type,
      data: JSON.parse(message.data),
    };
    if (event.type === "run.completed") source.close(); // or it reconnects to a finished run
    handlers.onEvent(event);
  };
  for (const type of EVENT_TYPES) source.addEventListener(type, onEvent);

  source.onopen = () => {
    handlers.onOpen(opened); // opened before: the browser reconnected by itself
    opened = true;
  };
  source.onerror = () => {
    if (source.readyState !== EventSourceClass.CLOSED) {
      handlers.onLost();
      return;
    }
    if (received === 0) handlers.onGone(); // non-200 on the first request: the run is gone
  };
  return { close: () => source.close() };
}

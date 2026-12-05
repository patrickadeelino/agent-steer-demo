// Commands go up as plain POSTs. Each call returns the HTTP status the page shows.

const JSON_HEADERS = { "Content-Type": "application/json" };

export async function createRun(task) {
  const response = await fetch("/runs", {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ task }),
  });
  if (!response.ok) return { status: response.status, runId: null };
  return { status: response.status, runId: (await response.json()).run_id };
}

// The client generates message.id, so sending it again is safe (202, not queued twice).
export async function sendMessage(runId, message) {
  const response = await fetch(`/runs/${runId}/messages`, {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify(message),
  });
  return response.status;
}

// Demo only: the server ends the stream; EventSource reconnects with Last-Event-ID.
export async function dropStreams(runId) {
  await fetch(`/runs/${runId}/drop-streams`, { method: "POST" });
}

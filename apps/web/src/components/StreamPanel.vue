<script setup>
defineProps({
  runId: { type: String, default: null },
  received: { type: Number, required: true },
  sent: { type: Number, required: true },
  connection: { type: String, required: true },
  lastId: { type: Number, required: true },
  reconnects: { type: Number, required: true },
  canDrop: { type: Boolean, required: true },
});
defineEmits(["drop"]);
</script>

<template>
  <section class="card stream">
    <div class="eyebrow"><span>Stream ↓</span><small>GET /runs/{id}/events</small></div>
    <div class="directions">
      <div class="direction"><b>↓ SSE</b><span>events received</span><strong>{{ received }}</strong></div>
      <div class="direction"><b>↑ POST</b><span>commands sent</span><strong>{{ sent }}</strong></div>
    </div>
    <dl>
      <dt>Run</dt><dd>{{ runId ? runId.slice(0, 8) : "–" }}</dd>
      <dt>Connection</dt><dd>{{ connection }}</dd>
      <dt>Last-Event-ID</dt><dd>{{ lastId || "–" }}</dd>
      <dt>Reconnections</dt><dd>{{ reconnects }}</dd>
    </dl>
    <button class="button" :disabled="!canDrop" @click="$emit('drop')">Drop the connection</button>
    <p class="hint">
      The browser reconnects by itself and sends <code>Last-Event-ID</code>; the server replays
      only what was missed.
    </p>
  </section>
</template>

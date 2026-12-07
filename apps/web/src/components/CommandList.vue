<script setup>
defineProps({
  commands: { type: Array, required: true },
  canResend: { type: Boolean, required: true },
});
defineEmits(["resend"]);
</script>

<template>
  <section class="card">
    <div class="eyebrow"><span>Commands sent ↑</span><small>POST /runs/{id}/messages</small></div>
    <ul class="commands">
      <li v-if="commands.length === 0" class="empty">No corrections yet. Type one in the chat while the run is active.</li>
      <li v-for="command in commands" :key="command.key" class="command">
        <div class="top">
          <span>id {{ command.id.slice(0, 8) }}{{ command.resent ? " · resent" : "" }}</span>
          <span class="status" :class="{ conflict: command.conflict }">{{ command.status }}</span>
        </div>
        <p>{{ command.text }}</p>
        <div class="state">{{ command.state }}</div>
      </li>
    </ul>
    <button class="button" :disabled="!canResend" @click="$emit('resend')">Resend last (same id)</button>
    <p class="hint">
      The id is generated here, so resending is safe: the server answers <code>202</code> again
      without queueing twice. After the run ends, a new id gets <code>409</code>.
    </p>
  </section>
</template>

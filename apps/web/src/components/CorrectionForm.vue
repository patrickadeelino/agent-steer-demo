<script setup>
import { ref } from "vue";

defineProps({
  disabled: { type: Boolean, required: true },
  canResend: { type: Boolean, required: true },
});
const emit = defineEmits(["send", "resend"]);
const text = ref("");

function send() {
  const value = text.value.trim();
  if (!value) return;
  text.value = "";
  emit("send", value);
}
</script>

<template>
  <section class="card composer">
    <div class="eyebrow"><span>Send a correction</span><small>POST /runs/{id}/messages</small></div>
    <input
      v-model="text"
      placeholder="e.g. the timeout that bites us is in the nightly jobs: look at legacy/"
      :disabled="disabled"
      @keydown.enter="send"
    >
    <div class="composer-actions">
      <button class="button button--primary" :disabled="disabled" @click="send">Send</button>
      <button
        class="button"
        :disabled="!canResend"
        title="Send the last correction again with the same id"
        @click="$emit('resend')"
      >Resend last</button>
    </div>
    <p class="hint">
      The id is generated here, so resending is safe: the server answers <code>202</code> again
      without queueing twice. After the run ends, a new id gets <code>409</code>.
    </p>
  </section>
</template>

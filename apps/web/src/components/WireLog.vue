<script setup>
import { nextTick, ref, watch } from "vue";

const props = defineProps({ blocks: { type: Array, required: true } });
const pre = ref(null);

watch(() => props.blocks.length, async () => {
  await nextTick();
  pre.value.scrollTop = pre.value.scrollHeight;
});
</script>

<template>
  <details class="wire" open>
    <summary>Raw stream · text/event-stream</summary>
    <p class="wire-note">
      What actually crosses the wire. Each event has an <code>id</code>, which is what makes
      resuming possible.
    </p>
    <pre ref="pre">{{ blocks.length ? blocks.join("") : "(no stream yet)" }}</pre>
  </details>
</template>

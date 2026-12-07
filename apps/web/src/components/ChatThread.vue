<script setup>
import { nextTick, ref, watch } from "vue";
import ChatItem from "./ChatItem.vue";

const props = defineProps({
  rows: { type: Array, required: true },
  waiting: { type: Boolean, required: true },
});
const thread = ref(null);

// Follow the run as it grows, like a chat.
watch(() => [props.rows.length, props.waiting], async () => {
  await nextTick();
  thread.value.scrollTop = thread.value.scrollHeight;
});
</script>

<template>
  <div ref="thread" class="thread">
    <div class="thread-inner">
      <ChatItem v-for="row in rows" :key="row.id" :row="row" />
      <div v-if="waiting" class="waiting">Waiting for the model…</div>
    </div>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";

const props = defineProps({
  hero: { type: Boolean, required: true },
  active: { type: Boolean, required: true },
  queued: { type: Array, required: true },
  settings: { type: String, required: true },
  initial: { type: String, required: true },
});
const emit = defineEmits(["submit"]);
const text = ref(props.initial);
const box = ref(null);
const path = computed(() => (props.active ? "POST /runs/{id}/messages" : "POST /runs"));
const effect = computed(() => (props.active ? "enters the turn in progress" : "starts a new run"));

// The box grows with the text, like the chat apps.
async function grow() {
  await nextTick();
  box.value.style.height = "auto";
  box.value.style.height = `${box.value.scrollHeight}px`;
}
onMounted(() => {
  grow();
  document.fonts.ready.then(grow); // the bundled font changes where lines break
  window.addEventListener("resize", grow);
});
onUnmounted(() => window.removeEventListener("resize", grow));
watch([text, () => props.hero], grow); // leaving the middle changes the box height

function submit() {
  const value = text.value.trim();
  if (!value) return;
  text.value = "";
  emit("submit", value);
}
</script>

<template>
  <div class="composer-wrap">
    <div class="composer-inner">
      <!-- Accepted by the server, not in the loop yet: the queue the article contrasts with steer. -->
      <div v-for="item in queued" :key="item.id" class="queued">
        <span class="label">queued</span>
        <span>{{ item.text }}</span>
        <span class="queued-state">in the inbox, waiting for the loop</span>
      </div>
      <form class="composer" :class="{ hero }" @submit.prevent="submit">
        <textarea
          ref="box"
          v-model="text"
          :rows="hero ? 3 : 1"
          :aria-label="active ? 'Correction' : 'Task'"
          :placeholder="active ? 'Steer the running agent…' : 'Start a new run…'"
          @keydown.enter.exact.prevent="submit"
        ></textarea>
        <div class="composer-foot">
          <span v-if="hero" class="route">sends <code>{{ path }}</code> · {{ effect }}</span>
          <button class="button button--primary" type="submit">{{ active ? "Steer ↑" : "Start ↑" }}</button>
        </div>
      </form>
      <div v-if="!hero" class="composer-meta">
        <span class="route">sends <code>{{ path }}</code> · {{ effect }}</span>
        <span>{{ settings }}</span>
      </div>
    </div>
  </div>
</template>

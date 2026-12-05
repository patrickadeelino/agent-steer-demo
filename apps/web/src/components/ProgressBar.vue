<script setup>
import { computed, onMounted, ref } from "vue";

const props = defineProps({
  label: { type: String, required: true },
  kind: { type: String, required: true },
  ms: { type: Number, required: true },
  state: { type: String, required: true },
});

// Starts empty and fills in `ms`, the time the loop waits (decision window or tool).
const filled = ref(false);
onMounted(() => requestAnimationFrame(() => requestAnimationFrame(() => (filled.value = true))));
const fill = computed(() => (filled.value ? { width: "100%", transition: `width ${props.ms}ms linear` } : {}));
</script>

<template>
  <div class="bar">
    <span>{{ label }}</span>
    <span class="track"><span class="fill" :class="kind" :style="fill"></span></span>
    <span class="state">{{ state }}</span>
  </div>
</template>

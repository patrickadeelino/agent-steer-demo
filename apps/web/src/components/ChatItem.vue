<script setup>
import ProgressBar from "./ProgressBar.vue";

defineProps({ row: { type: Object, required: true } });
</script>

<template>
  <!-- Text interpolation, never v-html: model and tool text is not markup. -->
  <div v-if="row.kind === 'task' || row.kind === 'user'" class="msg-user" :class="{ steer: row.kind === 'user' }">
    <div class="bubble">{{ row.title }}</div>
    <div class="under">
      <span v-if="row.point" class="point">{{ row.point }}</span>
      <span>{{ row.meta }} · #{{ row.id }}</span>
    </div>
  </div>
  <div v-else-if="row.kind === 'tool'" class="tool" :class="{ skipped: row.skipped }">
    <div class="tool-head"><span class="label">tool · #{{ row.id }}</span><code>{{ row.title }}</code></div>
    <div class="note">{{ row.meta }}</div>
    <div class="bars"><ProgressBar v-for="bar in row.bars" :key="bar.label" v-bind="bar" /></div>
    <details v-if="row.output != null"><summary>output</summary><pre>{{ row.output }}</pre></details>
  </div>
  <div v-else-if="row.kind === 'model'" class="answer">
    <span class="label">agent · #{{ row.id }}</span>
    <p>{{ row.title }}</p>
  </div>
  <div v-else class="divider">{{ row.title }} · {{ row.meta }} · #{{ row.id }}</div>
</template>

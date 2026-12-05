<script setup>
import ProgressBar from "./ProgressBar.vue";

defineProps({ row: { type: Object, required: true } });

const CHIPS = { run: "run", tool: "tool", model: "model", user: "you" };
</script>

<template>
  <!-- Text interpolation, never v-html: model and tool text is not markup. -->
  <li class="row" :class="{ skipped: row.skipped, inject: row.kind === 'user', done: row.done }">
    <span class="id">#{{ row.id }}</span>
    <span><span class="chip" :class="row.kind">{{ CHIPS[row.kind] }}</span></span>
    <div class="body">
      <strong>{{ row.title }}</strong>
      <div v-if="row.meta" class="meta">{{ row.meta }}</div>
      <div v-if="row.bars" class="bars">
        <ProgressBar v-for="bar in row.bars" :key="bar.label" v-bind="bar" />
      </div>
      <pre v-if="row.output != null">{{ row.output }}</pre>
      <span v-if="row.point" class="point">entered at {{ row.point }}</span>
    </div>
  </li>
</template>

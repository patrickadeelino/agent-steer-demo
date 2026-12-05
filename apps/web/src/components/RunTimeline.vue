<script setup>
import TimelineRow from "./TimelineRow.vue";

defineProps({
  rows: { type: Array, required: true },
  waiting: { type: Boolean, required: true },
  title: { type: String, required: true },
  meta: { type: String, required: true },
});
</script>

<template>
  <section class="card">
    <div class="eyebrow"><span>{{ title }}</span><small>{{ meta }}</small></div>
    <ol class="timeline">
      <TimelineRow v-for="row in rows" :key="row.id" :row="row" />
    </ol>
    <div v-if="waiting" class="waiting">Waiting for the model…</div>
    <div class="legend" aria-hidden="true">
      <span><i class="chip model">model</i> answer</span>
      <span><i class="chip tool">tool</i> called · window · result</span>
      <span><i class="chip user">you</i> correction entered the loop</span>
    </div>
  </section>
</template>

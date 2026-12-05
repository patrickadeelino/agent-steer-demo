<script setup>
const task = defineModel({ type: String, required: true });
defineProps({ settings: { type: String, required: true } });
defineEmits(["start"]);
</script>

<template>
  <section class="card task">
    <div class="eyebrow"><span>Task</span><small>The agent sees a fake repository in memory</small></div>
    <textarea v-model="task"></textarea>
    <div class="task-actions">
      <button class="button button--primary" @click="$emit('start')">Start run</button>
      <span class="settings">{{ settings }}</span>
    </div>
  </section>
</template>

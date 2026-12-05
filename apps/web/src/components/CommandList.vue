<script setup>
defineProps({ commands: { type: Array, required: true } });
</script>

<template>
  <section class="card">
    <div class="eyebrow"><span>Commands sent ↑</span><small>one POST each</small></div>
    <ul class="commands">
      <li v-if="commands.length === 0" class="empty">No corrections yet.</li>
      <li v-for="command in commands" :key="command.key" class="command">
        <div class="top">
          <span>id {{ command.id.slice(0, 8) }}{{ command.resent ? " · resent" : "" }}</span>
          <span class="status" :class="{ conflict: command.conflict }">{{ command.status }}</span>
        </div>
        <p>{{ command.text }}</p>
        <div class="state">{{ command.state }}</div>
      </li>
    </ul>
  </section>
</template>

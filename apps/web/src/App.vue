<script setup>
import { computed, ref, watch } from "vue";
import CommandList from "./components/CommandList.vue";
import CorrectionForm from "./components/CorrectionForm.vue";
import RunTimeline from "./components/RunTimeline.vue";
import StreamPanel from "./components/StreamPanel.vue";
import TaskForm from "./components/TaskForm.vue";
import WireLog from "./components/WireLog.vue";
import { useRun } from "./useRun.js";

const { state, start, send, resend, drop } = useRun();
const task = ref("Where is the HTTP timeout configured in this repository? Propose changing it to 30 seconds.");

// After a reload, the task comes back from run.started.
watch(() => state.view.task, (value) => {
  if (value) task.value = value;
});

const view = computed(() => state.view);
const active = computed(() => state.runId !== null && !state.over);
const settings = computed(() => {
  if (view.value.task === null) return "";
  const { window_ms: windowMs, tool_ms: toolMs } = view.value.durations;
  return `decision window ${windowMs / 1000} s · tool ${toolMs / 1000} s`;
});
const runTitle = computed(() => (state.runId ? `Run ${state.runId.slice(0, 8)}` : "Run"));
const runMeta = computed(() => {
  if (view.value.received === 0) return "Start a run to see its events";
  return `${view.value.received} events · last id ${view.value.lastId}`;
});
</script>

<template>
  <header class="topbar">
    <span class="brand">agent-steer-demo</span>
    <span class="topbar-center">Commands go up over POST · the stream comes down over SSE</span>
    <span class="pill" :class="state.pill.kind"><i></i><span>{{ state.pill.text }}</span></span>
  </header>

  <main class="page">
    <section class="header">
      <h1>Steer a running agent</h1>
      <p class="question">Can you correct an agent in the middle of its turn without a WebSocket?</p>
      <p>
        The run streams its events over SSE. A correction is a single POST. It enters the loop
        before the next tool runs, after the tool's result, or at the end of the turn.
      </p>
    </section>

    <TaskForm v-model="task" :settings="settings" @start="start(task)" />

    <div class="workspace">
      <RunTimeline :rows="view.rows" :waiting="view.waiting" :title="runTitle" :meta="runMeta" />

      <aside>
        <CorrectionForm :disabled="!active" :can-resend="state.lastMessage !== null" @send="send" @resend="resend" />
        <CommandList :commands="view.commands" />
        <StreamPanel
          :received="view.received"
          :sent="view.commands.length"
          :connection="state.pill.text"
          :last-id="view.lastId"
          :reconnects="state.reconnects"
          :can-drop="active"
          @drop="drop"
        />
      </aside>
    </div>

    <WireLog :blocks="view.wire" />
  </main>
</template>

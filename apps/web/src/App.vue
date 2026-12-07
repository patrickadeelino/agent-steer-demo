<script setup>
import { computed } from "vue";
import ChatThread from "./components/ChatThread.vue";
import CommandList from "./components/CommandList.vue";
import Composer from "./components/Composer.vue";
import StreamPanel from "./components/StreamPanel.vue";
import WireLog from "./components/WireLog.vue";
import { useRun } from "./useRun.js";

const TASK = "Where is the HTTP timeout configured in this repository? Propose changing it to 30 seconds.";

const { state, start, send, resend, drop } = useRun();
const view = computed(() => state.view);
const active = computed(() => state.runId !== null && !state.over);
const empty = computed(() => view.value.rows.length === 0);
const settings = computed(() => {
  if (view.value.task === null) return "";
  const { window_ms: windowMs, tool_ms: toolMs } = view.value.durations;
  return `decision window ${windowMs / 1000} s · tool ${toolMs / 1000} s`;
});

// One box for both commands: a new run when none is active, a correction otherwise.
function submit(text) {
  if (active.value) send(text);
  else start(text);
}
</script>

<template>
  <header class="topbar">
    <span class="brand">agent-steer-demo</span>
    <span class="topbar-center">Commands go up over POST · the stream comes down over SSE</span>
    <span class="pill" :class="state.pill.kind"><i></i><span>{{ state.pill.text }}</span></span>
  </header>

  <div class="layout">
    <main class="chat" :class="{ empty }">
      <section v-if="empty" class="intro">
        <h1>Steer a running agent</h1>
        <p>Can you correct an agent in the middle of its turn without a WebSocket?</p>
      </section>
      <ChatThread v-else :rows="view.rows" :waiting="view.waiting" />
      <!-- After a reload the run may still be active: an empty box, so Enter cannot steer with the task. -->
      <Composer
        :hero="empty"
        :active="active"
        :queued="view.queued"
        :settings="settings"
        :initial="state.runId ? '' : TASK"
        @submit="submit"
      />
      <p v-if="empty" class="intro-note">
        While the agent works, write a correction in the same box: it goes up as one POST and enters
        the loop before the next tool runs, after the tool's result, or at the end of the turn.
      </p>
    </main>

    <aside>
      <CommandList :commands="view.commands" :can-resend="state.lastMessage !== null" @resend="resend" />
      <StreamPanel
        :run-id="state.runId"
        :received="view.received"
        :sent="view.commands.length"
        :connection="state.pill.text"
        :last-id="view.lastId"
        :reconnects="state.reconnects"
        :can-drop="active"
        @drop="drop"
      />
      <WireLog :blocks="view.wire" />
    </aside>
  </div>
</template>

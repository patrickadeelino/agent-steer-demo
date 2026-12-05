# Writing the page

- Vue 3 with `<script setup>`, built by Vite. No other framework or state library.
- The protocol stays out of components, in plain modules a reader can follow
  without Vue:
  - `api.js`: the POSTs (`/runs`, `/runs/{id}/messages`, `/runs/{id}/drop-streams`);
  - `stream.js`: the `EventSource`, one listener per named event;
  - `runView.js`: events to screen state, pure and tested.
- Components receive state through props and report actions through events.
  `useRun.js` is the only place that connects the modules to Vue.
- Model and tool text is shown with text interpolation, never `v-html`.
- One stylesheet, `src/style.css`, with the blog's tokens. Fonts are bundled
  (`@fontsource-variable`), so the page makes no request outside the demo.

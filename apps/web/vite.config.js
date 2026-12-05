import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

// In development Vite forwards the API routes to uvicorn; in Docker, nginx does.
export default defineConfig({
  plugins: [vue()],
  server: {
    host: "127.0.0.1",
    proxy: { "/runs": "http://127.0.0.1:8000" },
  },
});

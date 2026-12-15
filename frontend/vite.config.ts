import { readingForms } from "./readingForms";
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

export default defineConfig({
  plugins: [svelte()],
  define: { __READING_FORMS__: JSON.stringify(readingForms()) },
  build: {
    rollupOptions: {
      input: ["index.html", "docs/api.html", "docs/integration.html", "docs/privacy.html"],
    },
  },
  server: { proxy: { "/api": "http://localhost:8080" } },
  test: { include: ["tests/**/*.test.ts"] },
});

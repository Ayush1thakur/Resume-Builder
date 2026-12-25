import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The Python server is API-only. Vite serves the UI and forwards /api to it (ATS_API overrides the address).
// `npm run dev` for development on :5173; `npm run build` then `npm run preview` to serve the built app on :4173.
const proxy = { "/api": process.env.ATS_API || "http://127.0.0.1:8765" };

export default defineConfig({
  plugins: [react()],
  server: { proxy },
  preview: { proxy },
  build: { outDir: "dist", emptyOutDir: true },
  test: { environment: "jsdom", testTimeout: 30000, setupFiles: ["./src/test/setup.js"], css: false },
});

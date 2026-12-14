import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  worker: { format: "es" }, // MapLibre's worker is an ES module
  // In dev the app calls /api on its own origin and Vite forwards it to Django, so any port works.
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8000" } },
});

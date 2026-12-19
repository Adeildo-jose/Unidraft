/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Em desenvolvimento, /api é repassado para a API (uvicorn na porta 8000):
// o navegador fala com uma única origem e não depende de CORS.
const API = process.env.UNIDRAFT_API ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: API, changeOrigin: true, rewrite: (caminho) => caminho.replace(/^\/api/, "") },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/testes/preparar.ts"],
    css: false,
    // Fora do navegador não há página para resolver o "/api" relativo.
    env: { VITE_API_URL: "http://localhost/api" },
  },
});

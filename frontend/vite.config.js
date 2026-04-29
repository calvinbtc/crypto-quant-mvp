import { fileURLToPath, URL } from "node:url";

import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  build: {
    outDir: "../src/quant_mvp/static",
    emptyOutDir: true,
    assetsDir: "assets",
    chunkSizeWarningLimit: 1500,
  },
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/strategies": "http://127.0.0.1:8000",
      "/data": "http://127.0.0.1:8000",
      "/backtests": "http://127.0.0.1:8000",
      "/experiments": "http://127.0.0.1:8000",
      "/simulations": "http://127.0.0.1:8000",
      "/leaderboard": "http://127.0.0.1:8000",
    },
  },
});

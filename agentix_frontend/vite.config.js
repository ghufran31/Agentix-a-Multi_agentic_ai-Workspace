import path from "node:path"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(import.meta.dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.AGENTIX_DEV_API_TARGET || "https://api-agentix.duckdns.org",
        changeOrigin: true,
        secure: true,
      },
      "/ws": {
        target: process.env.AGENTIX_DEV_API_TARGET || "https://api-agentix.duckdns.org",
        ws: true,
        changeOrigin: true,
        secure: true,
      },
    },
  },
})

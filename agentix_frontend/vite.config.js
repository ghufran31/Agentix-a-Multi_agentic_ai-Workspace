import path from "node:path"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ mode }) => {
  const { AGENTIX_DEV_API_TARGET } = loadEnv(mode, import.meta.dirname, "AGENTIX_DEV_")
  const backend = AGENTIX_DEV_API_TARGET || "http://127.0.0.1:8000"
  return {
    plugins: [react()],
    resolve: {
      alias: {
        "@": path.resolve(import.meta.dirname, "./src"),
      },
    },
    server: {
      port: 5173,
      proxy: {
        "/api": { target: backend, changeOrigin: true },
        "/ws": { target: backend, changeOrigin: true, ws: true },
      },
    },
  }
})

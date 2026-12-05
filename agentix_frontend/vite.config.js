import { realpathSync } from "node:fs"
import path from "node:path"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

export default defineConfig(({ mode }) => {
  // Use the same Windows drive casing for Vite's root and aliased imports.
  const root = realpathSync.native(import.meta.dirname)
  const { AGENTIX_DEV_API_TARGET } = loadEnv(mode, root, "AGENTIX_DEV_")
  const backend = AGENTIX_DEV_API_TARGET || "http://127.0.0.1:8000"
  return {
    root,
    plugins: [react()],
    resolve: {
      dedupe: ["react", "react-dom"],
      alias: {
        "@": path.resolve(root, "src"),
      },
    },
    server: {
      port: 5173,
      strictPort: true,
      proxy: {
        "/api": { target: backend, changeOrigin: true },
        "/ws": { target: backend, changeOrigin: true, ws: true },
      },
    },
  }
})

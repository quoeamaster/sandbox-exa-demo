import tailwindcss from '@tailwindcss/vite'
import vue from '@vitejs/plugin-vue'
import { defineConfig, loadEnv } from 'vite'

// API paths of the `search` service. In dev (and `vite preview`) they are proxied to it, so the
// browser only ever talks to one origin, exactly as in production where `search` serves the SPA.
const API_PATHS = /^\/(search|schemas|reports|health)(\/|\?|$)/

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.SEARCH_PROXY_TARGET || 'http://localhost:8000'
  const proxy = { [API_PATHS.source]: { target, changeOrigin: true } }

  return {
    plugins: [vue(), tailwindcss()],
    server: { proxy },
    preview: { proxy },
  }
})

import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
  server: {
    // The FastAPI backend serves everything under /api; nginx does the same in production.
    // Inside Docker the API is at http://api:8000 (see docker-compose.override.yml).
    // ws: the exam clock and the live view come over WebSockets under /api too.
    proxy: { '/api': { target: process.env.API_URL ?? 'http://localhost:8000', ws: true } },
    // File change events don't reach Docker from a Windows drive, so poll when asked to
    watch: { usePolling: process.env.WATCH_POLLING === 'true' },
  },
})

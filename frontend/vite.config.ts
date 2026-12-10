import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
  worker: { format: 'es' },
  // MapLibre is most of the app's size and can't be split any smaller.
  build: { chunkSizeWarningLimit: 1500 },
})

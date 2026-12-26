import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // While developing, the page runs on :5173 and the Python API on :8000.
  // This line forwards every /api call to Python.
  server: { proxy: { '/api': 'http://localhost:8000' } },
  build: { chunkSizeWarningLimit: 900 },
})

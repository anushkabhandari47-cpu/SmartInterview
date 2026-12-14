import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  base: './',
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/auth': 'http://127.0.0.1:8000',
      '/interviews': 'http://127.0.0.1:8000',
      '/learner': 'http://127.0.0.1:8000',
      '/recommendations': 'http://127.0.0.1:8000',
      '/profile': 'http://127.0.0.1:8000',
      '/rag': 'http://127.0.0.1:8000',
      '/system': 'http://127.0.0.1:8000',
      '/admin': 'http://127.0.0.1:8000',
      '/coding': 'http://127.0.0.1:8000',
      '/api': 'http://127.0.0.1:8000',
    }
  }
})

import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    strictPort: true,
    // Codespaces serves forwarded ports from this domain.
    allowedHosts: ['.app.github.dev'],
    // The browser only talks to Vite, which passes /api/* to the backend.
    // This avoids CORS and works the same locally and in a Codespace.
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})

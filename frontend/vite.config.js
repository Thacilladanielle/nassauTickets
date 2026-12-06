import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// O React chama /api/... e o Vite encaminha para o backend Flask (porta 5000).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})

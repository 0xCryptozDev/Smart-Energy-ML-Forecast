import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev proxy: ส่ง request /api/* ไปยัง FastAPI backend ที่รันอยู่ port 8000
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})

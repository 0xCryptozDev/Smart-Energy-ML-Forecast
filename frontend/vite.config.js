import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev proxy: ส่ง request /api/* ไปยัง FastAPI backend ที่รันอยู่ port 8000
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        // แยก vendor เป็นชั้น cache ยาว — หน้าอื่น ๆ ไม่ต้องโหลด recharts ซ้ำ
        manualChunks: {
          react: ['react', 'react-dom'],
          recharts: ['recharts'],
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      // GET /health อยู่นอก prefix /api/v1 — ต้อง proxy แยก (ใช้โดยจุดสถานะใน sidebar)
      '/health': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})

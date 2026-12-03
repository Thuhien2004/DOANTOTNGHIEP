import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
// Chuyển tiếp /api tới Backend (FastAPI) khi chạy dev
export default defineConfig({ plugins: [react()], server: { port: 5173, host: true, allowedHosts: true, proxy: { '/api': 'http://localhost:8000' } } })

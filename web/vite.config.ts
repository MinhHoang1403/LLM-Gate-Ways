// Cấu hình Vite: plugin React, Tailwind CSS, alias "@/" trỏ vào src/,
// và proxy /api sang khối api khi chạy `npm run dev` (kế hoạch mục 10.2, bước 3).
import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, './src') },
  },
  server: {
    proxy: {
      // Địa chỉ api khi phát triển; trong Docker thì Caddy chuyển /api/* (web/Caddyfile).
      '/api': process.env.API_URL ?? 'http://127.0.0.1:8000',
    },
  },
})

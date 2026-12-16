import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

/*
 * Mini App backendga /api orqali murojaat qiladi. Lokalda Vite uni 127.0.0.1:8000 ga uzatadi,
 * serverda nginx xuddi shunday qiladi.
 *
 * Telegram ichida sinash uchun dev server HTTPS tunnel (cloudflared) orqali internetga chiqariladi.
 * Shuning uchun proksi faqat Mini App ishlatadigan yo'llarni o'tkazadi: panel logini, xodimlar
 * endpointlari va /internal/* tashqaridan ko'rinmaydi (panelning o'z dev serveri bor — 5173).
 */
const MINIAPP_API = /^\/api\/(public\/|auth\/telegram$|auth\/refresh$|me(\/|$|\?)|files\/)/

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    allowedHosts: ['.trycloudflare.com'],
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
        // false — Vite 404 qaytaradi, so'rov backendga bormaydi
        bypass: (req) => (MINIAPP_API.test(req.url ?? '') ? undefined : false),
      },
    },
  },
})

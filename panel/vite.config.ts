import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Panel backendga /api orqali murojaat qiladi.
// Lokalda Vite uni 127.0.0.1:8000 ga uzatadi, serverda esa nginx xuddi shunday qiladi.
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // telefondan ham ochish uchun (bir xil Wi-Fi tarmog'ida)
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})

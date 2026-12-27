/** Configuración de Vite: plugins y servidor de desarrollo. */

import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // `@/` apunta a `src/`, igual que en `tsconfig.app.json`.
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  // El navegador solo habla con Vite; `/ws` y `/api` se reenvían al backend de Python.
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/ws': { target: 'ws://127.0.0.1:8787', ws: true },
      '/api': { target: 'http://127.0.0.1:8787' },
    },
  },
})

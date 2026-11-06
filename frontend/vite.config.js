import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // Por defecto el build se sirve desde Django en /static/. Para publicar
  // SOLO el frontend en Vercel u otro CDN, define VITE_BUILD_BASE=/.
  base: process.env.VITE_BUILD_BASE || (process.env.NODE_ENV === 'production' ? '/static/' : '/'),
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/admin': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/static': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    emptyOutDir: true,
  },
})
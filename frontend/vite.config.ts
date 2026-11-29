import tailwind from '@tailwindcss/vite'
import { defineConfig } from 'vite'
export default defineConfig({
  plugins: [tailwind()],
  server: { proxy: { '/api': { target: 'http://127.0.0.1:8000' } } },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('/node_modules/zrender/')) return 'chart-renderer'
          if (id.includes('/node_modules/echarts/')) return 'charts'
          if (id.includes('/node_modules/')) return 'vendor'
        },
      },
    },
  },
})

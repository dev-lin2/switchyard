import vue from '@vitejs/plugin-vue'
import { defineConfig } from 'vite'

const backend = 'http://127.0.0.1:8000'
export default defineConfig({
  plugins: [vue()],
  server: { proxy: { '/api': backend, '/v1': backend, '/docs': backend, '/guide': backend, '/openapi.json': backend } },
})

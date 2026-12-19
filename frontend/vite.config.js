import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    // все /api в режиме разработки уходят на FastAPI, никакого CORS
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})

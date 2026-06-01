import { defineConfig } from 'vite'

// https://vitejs.dev/config/
export default defineConfig({
  base: '/songpa-viewer/',
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
  }
})
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { fileURLToPath } from 'url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// https://vite.dev/config/
export default defineConfig({
  base: '/', // Required for cPanel root domain deployment
  server: {
    port: 8084,
    host: true,
    allowedHosts: ['kawangizi.my.id', '.kawangizi.my.id'],
    hmr: {
      clientPort: 8084,
    },
  },
  preview: {
    port: 8084,
    host: true,
    allowedHosts: ['kawangizi.my.id', '.kawangizi.my.id'],
  },
  plugins: [
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      'next/image': path.resolve(__dirname, './src/components/ui/Image.jsx'),
    },
  },
})

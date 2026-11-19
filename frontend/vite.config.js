import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'path'
import { fileURLToPath } from 'url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const isMobile = mode.startsWith('mobile')

  return {
    plugins: [
      react(),
      tailwindcss(),
      // Rename mobile.html to index.html inside dist-mobile
      isMobile && {
        name: 'rename-mobile-html-to-index',
        enforce: 'post',
        generateBundle(_, bundle) {
          if (bundle['mobile.html']) {
            bundle['mobile.html'].fileName = 'index.html'
          }
        },
      },
    ].filter(Boolean),
    build: {
      outDir: isMobile ? 'dist-mobile' : 'dist',
      emptyOutDir: true,
      rollupOptions: isMobile
        ? { input: path.resolve(__dirname, 'mobile.html') }
        : { input: path.resolve(__dirname, 'index.html') },
    },
    server: {
      port: 5173,
      proxy: {
        // Proxy API calls to Django dev server — avoids CORS issues during dev
        '/api': {
          target: 'http://127.0.0.1:8000',
          changeOrigin: true,
        },
      },
    },
  }
})

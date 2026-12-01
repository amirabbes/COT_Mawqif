import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'

// `npm run dev:aws` : interface lancée en local, données du serveur AWS. Vite relaie /remote-api et /remote-iam vers
// https://api.<domaine> et https://iam.<domaine> : le navigateur ne parle qu'à localhost, donc pas de blocage CORS.
// Domaine : variable MAWQIF_DOMAIN (par défaut mawqif.duckdns.org).
const PORT = 5174
const DOMAIN = process.env.MAWQIF_DOMAIN ?? 'mawqif.duckdns.org'
const relay = (service: 'api' | 'iam') => ({
  target: `https://${service}.${DOMAIN}`,
  changeOrigin: true,
  ws: service === 'api',
  headers: { Origin: `https://www.${DOMAIN}` },
  rewrite: (path: string) => path.replace(/^\/remote-(api|iam)/, ''),
})

export default defineConfig(({ mode }) => ({
  server: {
    port: PORT,
    host: true,
    proxy: mode === 'aws' ? { '/remote-api': relay('api'), '/remote-iam': relay('iam') } : undefined,
  },
  define: mode === 'aws'
    ? {
        'import.meta.env.VITE_API_URL': JSON.stringify(`http://localhost:${PORT}`),
        'import.meta.env.VITE_API_PREFIX': JSON.stringify('/remote-api'),
        'import.meta.env.VITE_IAM_URL': JSON.stringify(`http://localhost:${PORT}`),
        'import.meta.env.VITE_IAM_PREFIX': JSON.stringify('/remote-iam'),
      }
    : {},
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      devOptions: { enabled: true },    // PWA testable avec `npm run dev`
      manifest: {
        name: 'Mawqif Admin',                 // 'Mawqif Admin' pour l'admin
        short_name: 'Mawqif Admin',
        description: 'Stationnement intelligent',
        lang: 'fr',
        theme_color: '#0f172a',
        background_color: '#ffffff',
        display: 'standalone',
        start_url: '/',
        icons: [
          { src: 'pwa-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'pwa-512.png', sizes: '512x512', type: 'image/png' },
          { src: 'pwa-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
        ],
      },
    }),
  ],
}))

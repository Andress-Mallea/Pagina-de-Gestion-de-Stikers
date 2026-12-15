import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const DJANGO_TARGET = process.env.VITE_DEV_DJANGO_TARGET || 'http://localhost:8000';
const FLASK_TARGET = process.env.VITE_DEV_FLASK_TARGET || 'http://localhost:5000';

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 3000,
    strictPort: false,
    proxy: {
      // Imágenes subidas a Django (MEDIA_URL = /media/)
      '^/media/': {
        target: DJANGO_TARGET,
        changeOrigin: true,
      },
      // Regla específica primero: /api/ferias/:id/conteos pertenece a Django (core), no a Flask (ops)
      '^/api/ferias/[^/]+/conteos': {
        target: DJANGO_TARGET,
        changeOrigin: true,
        cookieDomainRewrite: '',
      },
      // Rutas de Django (:8000)
      '^/api/(auth|catalogo|categorias|disenos|pedidos-proveedor|lotes-impresion|inventario|mermas|mis-encargos|encargos|admin/(inventario-ranking|roles|usuarios))':
        {
          target: DJANGO_TARGET,
          changeOrigin: true,
          cookieDomainRewrite: '',
        },
      // Rutas de Flask (:5000)
      '^/api/(ferias|ventas|mis-comprobantes|tipos-gasto|admin/(rentabilidad-ferias|auditoria-caja|auditoria-anulaciones))':
        {
          target: FLASK_TARGET,
          changeOrigin: true,
          cookieDomainRewrite: '',
        },
    },
  },
});
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import { loadEnv } from 'vite';

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  const proxyTarget = env.DEV_API_PROXY_TARGET || 'http://127.0.0.1:5000';

  return {
    plugins: [react()],
    base: command === 'build' ? '/static/dist/' : '/',
    resolve: {
      alias: {
        '@': path.resolve(__dirname, 'src'),
      },
    },
    server: {
      port: 5173,
      proxy: {
        '/api': proxyTarget,
        '/ticket/api': proxyTarget,
        '/chatbot/ask': proxyTarget,
        '/technician/analytics': proxyTarget,
        '/attachments': proxyTarget,
        '/saas/export': proxyTarget,
        '/saas/backups/download': proxyTarget,
        '/saas/invoices': proxyTarget,
        '/static': proxyTarget,
      },
    },
    build: {
      outDir: path.resolve(__dirname, '../app/static/dist'),
      emptyOutDir: true,
      sourcemap: false,
    },
  };
});

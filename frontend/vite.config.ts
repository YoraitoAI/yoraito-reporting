import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: '/static/',
  plugins: [react()],
  build: {
    outDir: '../src/yoraito_reporting/web/static',
    emptyOutDir: false,
  },
  server: { port: 5173 },
});
import { resolve } from 'node:path';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  // Relative addresses, so the built site also works from a subfolder.
  base: './',
  build: {
    target: 'es2023',
    rollupOptions: {
      input: {
        home: resolve(import.meta.dirname, 'index.html'),
        check: resolve(import.meta.dirname, 'check/index.html'),
      },
    },
  },
  server: { fs: { allow: ['..'] } }, // The shared examples and the model's description live in ../contract.
  test: { include: ['src/**/*.test.ts'] },
});

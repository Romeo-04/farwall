import { statSync } from 'node:fs';
import { resolve } from 'node:path';
import { defineConfig } from 'vitest/config';

const here = (path: string) => resolve(import.meta.dirname, path);

export default defineConfig({
  // Relative addresses, so the built site also works from a subfolder.
  base: './',
  build: {
    target: 'es2023',
    rollupOptions: { input: { home: here('index.html'), check: here('check/index.html') } },
  },
  worker: { format: 'es' },
  // How much there is to load, for the progress shown on the page.
  define: { RUNTIME_BYTES: statSync(here('node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm')).size },
  server: { fs: { allow: ['..'] } }, // The model, its description and the shared examples live in ../contract.
  test: { include: ['src/**/*.test.ts'] },
});

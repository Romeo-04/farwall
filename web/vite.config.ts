import { createHash } from 'node:crypto';
import { statSync } from 'node:fs';
import { resolve } from 'node:path';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

const here = (path: string) => resolve(import.meta.dirname, path);

/** Writes the privacy promise into the built pages, where the browser enforces it: no address but our own, no script but ours. */
const onlyOurOwn: Plugin = {
  name: 'only-our-own',
  apply: 'build',
  transformIndexHtml: {
    order: 'post',
    handler(html) {
      const written = [...html.matchAll(/<script>([^]*?)<\/script>/g)].map(([, code]) => `'sha256-${createHash('sha256').update(code).digest('base64')}'`);
      const content = ["default-src 'none'", ["script-src 'self' 'wasm-unsafe-eval'", ...written].join(' '), "worker-src 'self'", "connect-src 'self'",
        "img-src 'self' blob: data:", "style-src 'self'", "font-src 'self'", "base-uri 'none'", "form-action 'none'"].join('; ');
      return [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content }, injectTo: 'head-prepend' }];
    },
  },
};

export default defineConfig({
  // Relative addresses, so the built site also works from a subfolder.
  base: './',
  build: {
    target: 'es2023',
    rollupOptions: { input: { home: here('index.html'), check: here('check/index.html') } },
  },
  worker: { format: 'es' },
  plugins: [onlyOurOwn],
  // How much there is to load, for the progress shown on the page.
  define: { RUNTIME_BYTES: statSync(here('node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm')).size },
  server: { fs: { allow: ['..'] } }, // The model, its description and the shared examples live in ../contract.
  test: { include: ['src/**/*.test.ts'] },
});

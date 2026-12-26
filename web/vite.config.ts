import { createHash } from 'node:crypto';
import { readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';
import { withAnswers } from './src/landing/answers.ts';
import { ofModel, resultsHtml } from './src/landing/results.ts';

const here = (path: string) => resolve(import.meta.dirname, path);
const read = (path: string) => JSON.parse(readFileSync(here(path), 'utf8'));
const readOfModel = (path: string) => ofModel(read(path), read('../contract/model.json').sha256, path);

/** Writes the privacy promise into the built pages, where the browser enforces it: no address but our own, no script or style but ours. */
const onlyOurOwn: Plugin = {
  name: 'only-our-own',
  apply: 'build',
  transformIndexHtml: {
    order: 'post',
    handler(html) {
      // What stands in the page itself is allowed by its exact text.
      const inside = (tag: string) => [...html.matchAll(new RegExp(`<${tag}>([^]*?)</${tag}>`, 'g'))].map(([, text]) => ` 'sha256-${createHash('sha256').update(text).digest('base64')}'`).join('');
      const content = ["default-src 'none'", `script-src 'self' 'wasm-unsafe-eval'${inside('script')}`, "worker-src 'self'", "connect-src 'self'",
        "img-src 'self' blob: data:", `style-src 'self'${inside('style')}`, "font-src 'self'", "base-uri 'none'", "form-action 'none'"].join('; ');
      return [{ tag: 'meta', attrs: { 'http-equiv': 'Content-Security-Policy', content }, injectTo: 'head-prepend' }];
    },
  },
};

/** Every number the scripts wrote stands in the page itself, so it is there without any script. `FARWALL_RESULTS` tries other results. */
const written: Plugin = {
  name: 'written-numbers',
  transformIndexHtml: {
    order: 'pre',
    handler: (html) => withAnswers(html, readOfModel('../contract/readings.json'), read('src/check/examples.json')).replace('<!-- results -->', () =>
      resultsHtml(readOfModel(process.env.FARWALL_RESULTS ?? '../ml/results/page.json'))),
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
  plugins: [written, onlyOurOwn],
  // How much there is to load, for the progress shown on the page.
  define: { RUNTIME_BYTES: statSync(here('node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm')).size },
  server: { fs: { allow: ['..'] } }, // The model, its description and the shared examples live in ../contract.
  test: { include: ['src/**/*.test.ts'] },
});

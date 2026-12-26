/** The built site on a small host of its own, in a subfolder, that can go away or fail on purpose. */
import { createServer } from 'node:http';
import { readFileSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { extname, join, normalize } from 'node:path';

const KINDS = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.wasm': 'application/wasm', '.webp': 'image/webp', '.jpg': 'image/jpeg',
  '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.json': 'application/json', '.onnx': 'application/octet-stream' };

/** The site's own header rules, read as Cloudflare Pages and Netlify read them: an address that ends in `*`, then its headers. */
function rulesOf(folder) {
  const rules = [];
  for (const line of readFileSync(join(folder, '_headers'), 'utf8').split(/\r?\n/).filter((line) => line.trim())) {
    if (line.startsWith('/')) rules.push({ from: line.trim().slice(0, -1), headers: {} });
    else rules.at(-1).headers[line.slice(0, line.indexOf(':')).trim()] = line.slice(line.indexOf(':') + 1).trim();
  }
  return rules;
}

export async function openHost(folder) {
  // Two patterns: addresses that match get an error, or wait until the pattern is taken away.
  const host = { fails: null, holds: null }, rules = rulesOf(folder);
  const server = createServer(async ({ url }, answer) => {
    const path = decodeURIComponent(new URL(url, 'http://host').pathname);
    const own = Object.assign({}, ...rules.filter(({ from }) => path.startsWith(`/farwall${from}`)).map(({ headers }) => headers));
    const say = (status, body = '', kind = 'text/plain') => answer.writeHead(status, { 'content-type': kind, 'Cache-Control': 'no-cache', ...own }).end(body);
    if (!path.startsWith('/farwall/') || host.fails?.test(path)) return say(path.startsWith('/farwall/') ? 503 : 404);
    while (host.holds?.test(path)) await new Promise((go) => setTimeout(go, 50));
    const file = join(folder, normalize(path.slice('/farwall/'.length)), path.endsWith('/') ? 'index.html' : '');
    try { say(200, await readFile(file), KINDS[extname(file)]); } catch { say(404); }
  });
  await new Promise((open) => server.listen(0, '127.0.0.1', open));
  host.at = `http://127.0.0.1:${server.address().port}/farwall/`;
  host.close = () => new Promise((done) => { server.close(done); server.closeAllConnections(); });
  return host;
}

/**
 * Makes the pictures that stand in where there is no 3D, and the picture for shared links. Run it after every
 * change to the room, the tools or the poses: `npm run stills`, or only some of them with `npm run stills wall share`.
 */
import { writeFileSync } from 'node:fs';
import { createServer } from 'vite';
import { openBrowser, pause } from './checks/browser.mjs';

const place = (path) => new URL(path, import.meta.url);

/** The hero without its words, the photo behind the whole picture, and the name on the empty wall. */
const SHARE = `
  .top nav, .skip, .stage-wall .start, .stage-wall .lead { visibility: hidden !important }
  .top { padding-top: 22px !important }
  .brand { position: absolute !important; right: 48px }
  .stage-wall .photo { position: absolute !important; inset: 0 !important; width: 100% !important; height: 630px !important }`;

const server = await createServer({ root: import.meta.dirname, server: { port: 0 }, logLevel: 'error' });
await server.listen();
const site = `http://localhost:${server.httpServer.address().port}/`;
const browser = await openBrowser();
const wanted = process.argv.slice(2), wants = (name) => !wanted.length || wanted.includes(name);
const save = (path, base64) => { writeFileSync(place(path), Buffer.from(base64, 'base64')); console.log(path); };

try {
  const studio = await browser.openPage();
  await studio.goto(`${site}stills.html`);
  for (const name of await studio.until('window.ready && window.stills', 90)) {
    if (!wants(name)) continue;
    // Drawn at twice the size. Halving it here smooths the edges.
    const picture = await studio.run(`(async () => {
      const large = new Image(); large.src = window.still('${name}'); await large.decode();
      const small = Object.assign(document.createElement('canvas'), { width: large.width / 2, height: large.height / 2 });
      const pen = small.getContext('2d'); pen.imageSmoothingQuality = 'high'; pen.drawImage(large, 0, 0, small.width, small.height);
      return small.toDataURL('image/webp', 0.84).split(',')[1];
    })()`);
    save(`./public/stills/${name}.webp`, picture);
  }
  await studio.close();

  if (wants('share')) {
    const home = await browser.openPage({ width: 1200, height: 630 });
    await home.goto(site);
    await home.until("document.documentElement.classList.contains('drawn')", 90);
    await home.run(`document.head.append(Object.assign(document.createElement('style'), { textContent: \`${SHARE}\` })); dispatchEvent(new Event('resize'))`);
    await pause(6000); // The opening move, until the lens stands still.
    save('./public/stills/share.jpg', (await home.send('Page.captureScreenshot', { format: 'jpeg', quality: 88 })).data);
  }
} finally {
  await browser.close();
  await server.close();
}

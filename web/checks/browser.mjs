/** A real browser without a window, driven over its own debugging port. No library needed. */
import { spawn } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const PLACES = [
  process.env.CHROME,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
];
const FLAGS = ['--headless=new', '--remote-debugging-port=0', '--no-first-run', '--disable-component-update', '--disable-background-networking',
  '--disable-sync', '--disable-default-apps', '--disable-extensions', '--disable-crash-reporter', '--hide-scrollbars', '--ignore-gpu-blocklist'];

export const pause = (ms) => new Promise((go) => setTimeout(go, ms));

/** `without3d` takes WebGL away, as on a computer whose graphics card is blocked. */
export async function openBrowser({ without3d = false } = {}) {
  const program = PLACES.find((path) => path && existsSync(path));
  if (!program) throw new Error('No Chrome found. Set CHROME to its path.');
  const profile = mkdtempSync(join(tmpdir(), 'farwall-check-'));
  const running = spawn(program, [...FLAGS, `--user-data-dir=${profile}`, ...(without3d ? ['--disable-gpu', '--disable-3d-apis'] : []), 'about:blank'],
    { stdio: ['ignore', 'ignore', 'pipe'], env: { ...process.env, TMP: profile, TEMP: profile } });
  const address = await new Promise((found, failed) => {
    let said = '';
    running.stderr.on('data', (more) => { said += more; const at = said.match(/DevTools listening on (ws:\S+)/); if (at) found(at[1]); });
    setTimeout(() => failed(new Error('The browser did not start.')), 20000);
  });
  const line = new WebSocket(address);
  await new Promise((open) => { line.onopen = open; });

  let last = 0;
  const waiting = new Map(), pages = new Map();
  const send = (sessionId, method, params = {}) => new Promise((done, failed) => {
    waiting.set(++last, { done, failed });
    line.send(JSON.stringify({ id: last, method, params, sessionId }));
  });
  line.onmessage = ({ data }) => {
    const { id, result, error, method, params, sessionId } = JSON.parse(data);
    if (id) {
      const { done, failed } = waiting.get(id);
      waiting.delete(id);
      return error ? failed(new Error(error.message)) : done(result);
    }
    pages.get(sessionId)?.(method, params);
  };

  /** `text` is the size of normal text that the visitor has set in the browser, in pixels. */
  async function openPage({ width = 1280, height = 900, touch = false, calm = false, scripts = true, text = 16 } = {}) {
    const { targetId } = await send(undefined, 'Target.createTarget', { url: 'about:blank' });
    const { sessionId } = await send(undefined, 'Target.attachToTarget', { targetId, flatten: true });
    const page = { asked: [], faults: [], choosing: false, send: (method, params) => send(sessionId, method, params) };
    // The page and its workers report here, each worker over a line of its own.
    const hear = (method, params) => {
      if (method === 'Network.requestWillBeSent') page.asked.push(params.request.url);
      if (method === 'Page.fileChooserOpened') page.choosing = true;
      if (method === 'Runtime.exceptionThrown') page.faults.push(params.exceptionDetails.exception?.description ?? params.exceptionDetails.text);
      if (method === 'Log.entryAdded' && params.entry.level === 'error') page.faults.push(`${params.entry.text} ${params.entry.url ?? ''}`);
      if (method === 'Target.attachedToTarget') {
        pages.set(params.sessionId, hear);
        page.worker = (method, more) => send(params.sessionId, method, more);
        send(params.sessionId, 'Network.enable').then(() => send(params.sessionId, 'Runtime.runIfWaitingForDebugger')).catch(() => {}); // It may be gone already.
      }
    };
    pages.set(sessionId, hear);
    for (const part of ['Page', 'Runtime', 'Network', 'Log', 'DOM']) await page.send(`${part}.enable`);
    await page.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true });
    /** Gives the window another size, as a turned phone or a zoomed page does. */
    page.size = (width, height) => page.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: touch });
    await page.size(width, height);
    if (touch) await page.send('Emulation.setTouchEmulationEnabled', { enabled: true });
    if (calm) await page.send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-reduced-motion', value: 'reduce' }] });
    if (!scripts) await page.send('Emulation.setScriptExecutionDisabled', { value: true });
    if (text !== 16) await page.send('Page.setFontSizes', { fontSizes: { standard: text, fixed: Math.round(text * 13 / 16) } });

    page.goto = (url) => page.send('Page.navigate', { url });
    /** Runs code in the page, or in its newest worker with `page.worker`. */
    page.run = async (code, ask = page.send) => {
      const { result, exceptionDetails } = await ask('Runtime.evaluate', { expression: code, awaitPromise: true, returnByValue: true, userGesture: true });
      if (exceptionDetails) throw new Error(exceptionDetails.exception?.description ?? exceptionDetails.text);
      return result.value;
    };
    /** Waits until `code` gives something, and returns that. */
    page.until = async (code, seconds = 40) => {
      for (const end = Date.now() + seconds * 1000; Date.now() < end; await pause(50)) {
        const value = await page.run(`(() => { try { return ${code}; } catch { return null; } })()`);
        if (value) return value;
      }
      throw new Error(`Waited ${seconds} s for: ${code}`);
    };
    page.key = async (key, code = key, number = { Tab: 9, Enter: 13, ArrowRight: 39, ArrowLeft: 37, End: 35, Home: 36 }[key]) => {
      const press = { key, code, windowsVirtualKeyCode: number, ...(key === 'Enter' ? { text: '\r' } : {}) };
      await page.send('Input.dispatchKeyEvent', { type: 'keyDown', ...press });
      await page.send('Input.dispatchKeyEvent', { type: 'keyUp', ...press });
    };
    /** A click with the mouse on the middle of something. */
    page.click = async (what) => {
      const at = await page.run(`(({ x, y, width, height }) => ({ x: x + width / 2, y: y + height / 2 }))(document.querySelector('${what}').getBoundingClientRect())`);
      for (const type of ['mousePressed', 'mouseReleased']) await page.send('Input.dispatchMouseEvent', { type, ...at, button: 'left', clickCount: 1 });
    };
    page.choose = async (path) => { // What the browser does once a file was picked in its own window.
      const { result } = await page.send('Runtime.evaluate', { expression: "document.querySelector('[data-file]')" });
      await page.send('DOM.setFileInputFiles', { files: [path], objectId: result.objectId });
    };
    page.drop = async (path, x, y) => {
      const data = { items: [], files: [path], dragOperationsMask: 1 };
      for (const type of ['dragEnter', 'dragOver', 'drop']) await page.send('Input.dispatchDragEvent', { type, x, y, data });
    };
    page.swipe = async (from, to, steps = 12) => {
      const at = (share) => [{ x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share }];
      await page.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(0) });
      for (let step = 1; step <= steps; step++) { await page.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(step / steps) }); await pause(16); }
      await page.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    };
    page.close = () => send(undefined, 'Target.closeTarget', { targetId });
    return page;
  }

  async function close() {
    const gone = new Promise((done) => running.on('exit', done));
    send(undefined, 'Browser.close').catch(() => {});
    await Promise.race([gone, pause(4000)]);
    running.kill();
    for (let tries = 0; tries < 50; tries++) {
      try { return rmSync(profile, { recursive: true, force: true }); } catch { await pause(300); } // Windows lets go of the files a moment later.
    }
    console.log(`Left behind: ${profile}`);
  }
  return { openPage, close };
}

/**
 * Uses the built site as a visitor does and checks what it promises.
 *
 *     npm run build && npm run check:page
 *
 * P1 a photo is read with the host gone, and nothing is asked for   P2 every bad file gets a clear answer
 * P3 keyboard, touch and reduced motion work                        P4 the words are there without 3D, without scripts and in large text
 * M6 the browser reads the example photos as Python does                 And every link leads somewhere.
 */
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { openBrowser, pause } from './browser.mjs';
import { openHost } from './host.mjs';

const site = resolve(import.meta.dirname, '../dist'), photo = resolve(site, 'examples/kitchen.webp');
const READY = "/^Ready\\. You/.test(document.querySelector('[data-loading]').textContent)";
const state = (is) => `document.querySelector('#main').dataset.state === '${is}'`;
const words = (what) => `document.querySelector('${what}').textContent`;
const is = (name) => `document.documentElement.classList.contains('${name}')`;
const LENS = "document.querySelector('.numbers dd').firstChild.textContent";
/** Every line of numbers on the page: its name, its value, and its range. */
const NUMBERS = "Object.fromEntries([...document.querySelectorAll('.numbers dt')].map((name) => [name.textContent, [...name.nextElementSibling.childNodes].flatMap((part) => (part.textContent.match(/[\\d.]+/g) ?? []).map(Number))]))";
/** What the same model says about the same files in Python, written by `ml/scripts/read_pictures.py`. */
const IN_PYTHON = JSON.parse(readFileSync(resolve(import.meta.dirname, '../../contract/readings.json'), 'utf8')).examples;
/** An answer that belongs to the newest photo: every photo gets its own address in memory. */
const answered = (before) => `${state('answered')} && document.querySelector('.window img').src !== '${before}' && ${LENS}`;
const hung = "document.querySelector('.window img').src";

let failed = 0;
async function check(name, does) {
  const began = Date.now();
  try {
    const more = await does();
    console.log(`ok    ${name}${more ? `: ${more}` : ''} (${((Date.now() - began) / 1000).toFixed(1)} s)`);
  } catch (reason) {
    failed++;
    console.log(`FAIL  ${name}\n      ${reason.message}`);
  }
}
function must(is, otherwise) { if (!is) throw new Error(otherwise); }
/** Runs `use` with a fresh host and page, and looks for errors the page wrote down. */
async function visit(browser, path, how, use) {
  const host = await openHost(site), page = await browser.openPage(how);
  try {
    await use(page, host, () => page.goto(host.at + path));
  } finally {
    await page.close();
    await host.close();
  }
}

/** Puts a file made inside the page into the file field, as if it was chosen. */
const give = (make) => `(async () => {
  const all = new DataTransfer(), input = document.querySelector('[data-file]');
  all.items.add(await (async () => { ${make} })());
  input.files = all.files;
  input.dispatchEvent(new Event('change'));
})()`;
const painted = (width, height, name, type) => `
  const paper = new OffscreenCanvas(${width}, ${height}), pen = paper.getContext('2d'), sky = pen.createLinearGradient(0, 0, ${width}, ${height});
  sky.addColorStop(0, '#4a7'); sky.addColorStop(1, '#fd8');
  pen.fillStyle = sky; pen.fillRect(0, 0, ${width}, ${height});
  const file = new File([await paper.convertToBlob({ type: '${type}' })], '${name}', { type: '${type}' });`;
const bytes = (list) => `new Uint8Array(${JSON.stringify(list)})`;
const PNG_OF_600_MEGAPIXELS = [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82, 0, 0, 117, 48, 0, 0, 78, 32, 8, 2, 0, 0, 0, 0, 0, 0, 0];
const HEIC = [0, 0, 0, 24, 102, 116, 121, 112, 104, 101, 105, 99, 0, 0, 0, 0, 104, 101, 105, 99, 109, 105, 102, 49];
const BAD_FILES = [
  ['an empty file', "return new File([], 'a.jpg', { type: 'image/jpeg' });", 'This file is empty.'],
  ['a text file', "return new File(['hello'], 'a.txt', { type: 'text/plain' });", 'This file is not a photo.'],
  ['half a photo', `${painted(900, 600, 'a.jpg', 'image/jpeg')} return new File([(await file.arrayBuffer()).slice(0, 700)], 'a.jpg', { type: 'image/jpeg' });`, 'This photo is damaged.'],
  ['a tiny photo', `${painted(120, 90, 'a.png', 'image/png')} return file;`, 'This photo is too small: 120 x 90 pixels.'],
  ['a HEIC photo', `return new File([${bytes(HEIC)}], 'a.heic', { type: 'image/heic' });`, 'This browser cannot open HEIC photos.'],
  ['600 megapixels', `return new File([${bytes(PNG_OF_600_MEGAPIXELS)}], 'a.png', { type: 'image/png' });`, 'This photo is too large: 30,000 x 20,000 pixels.'],
];

const browser = await openBrowser();
try {
  await visit(browser, 'check/', {}, async (page, host, go) => {
    let lens;
    await check('P1 the page says when it no longer needs the internet', async () => {
      await go();
      await page.until(READY);
      must(page.asked.some((url) => url.includes('.onnx')), 'The count of requests missed the model, so it proves nothing.');
      await host.close();
      page.asked.length = 0;
    });
    const nothingAsked = () => {
      const out = page.asked.filter((url) => !/^(blob|data):/.test(url));
      must(out.length === 0, `Asked for ${out.join(', ')}`);
    };
    await check('P1 a chosen photo is read with the host gone', async () => {
      await page.choose(photo);
      lens = await page.until(answered(''));
      nothingAsked();
      return lens;
    });
    await check('P1 a dropped photo is read with the host gone', async () => {
      const before = await page.run(hung);
      await page.drop(photo, 400, 400);
      const again = await page.until(answered(before));
      nothingAsked();
      must(again === lens, `The same photo gave ${lens}, then ${again}`);
    });
    await check('P1 a pasted photo is read with the host gone', async () => {
      const before = await page.run(hung);
      await page.run(`(async () => {
        const file = await new Promise((done) => { const paper = new OffscreenCanvas(900, 700); paper.getContext('2d').drawImage(document.querySelector('.window img'), 0, 0, 900, 700); paper.convertToBlob({ type: 'image/png' }).then((blob) => done(new File([blob], 'a.png', { type: 'image/png' }))); });
        const clipboardData = new DataTransfer(); clipboardData.items.add(file);
        document.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true }));
      })()`);
      await page.until(answered(before));
      nothingAsked();
    });
    const here = {};
    await check('P1 all three examples work with the host gone', async () => {
      const lenses = [];
      for (const id of Object.keys(IN_PYTHON)) {
        await page.run('history.back()');
        await page.until(state('empty'));
        const before = await page.run(hung);
        await page.run(`document.querySelector('[data-example=${id}]').click()`);
        lenses.push(await page.until(answered(before)));
        here[id] = await page.run(NUMBERS);
      }
      nothingAsked();
      must(lenses[2] === lens, `The kitchen gave ${lens} as a file and ${lenses[2]} as an example`);
      return lenses.join(', ');
    });
    await check('M6 the browser reads the examples as Python does, within 1%', () => {
      const far = [];
      for (const [id, there] of Object.entries(IN_PYTHON)) {
        // The page rounds, so half a step of the last digit is allowed on top.
        for (const [name, values, half] of [['Lens', there.lens, 0.5], ['Shape when taken', there.true_shape, 0.005], ['Stretch', there.stretch, 0.005]]) {
          const shown = here[id]?.[name] ?? [];
          if (shown.length !== 3 || !values.every((value, i) => Math.abs(shown[i] - value) <= value * 0.01 + half)) far.push(`${id}, ${name}: ${shown} here, ${values} in Python`);
        }
      }
      must(far.length === 0, far.join('\n      '));
      return `${Object.keys(IN_PYTHON).length} photos, 9 numbers each`;
    });
    await check('P1 the browser had nothing to complain about', () => must(page.faults.length === 0, page.faults.join('\n      ')));
    await check('P1 the count sees a request, and neither the page nor its reader may ask strangers', async () => {
      for (const [who, ask] of [['page', page.send], ['reader', page.worker]]) {
        await page.run(`fetch('./anything-from-the-${who}').catch(() => {})`, ask);
        must(page.asked.some((url) => url.endsWith(who)), `A request of the ${who} went by unseen.`);
        const rule = await page.run(`new Promise((done) => {
          addEventListener('securitypolicyviolation', (event) => done(event.effectiveDirective), { once: true });
          fetch('https://example.com/').then(() => done('it went through'), () => setTimeout(() => done('no rule'), 500));
        })`, ask);
        must(rule === 'connect-src', `The ${who} asked a stranger: ${rule}`);
      }
    });
  });

  await visit(browser, 'check/', {}, async (page, _, go) => {
    await go();
    await page.until(READY);
    for (const [name, make, title] of BAD_FILES) {
      await check(`P2 ${name}`, async () => {
        await page.run(give(make));
        await page.until(`${words('[data-invite=title]')} === '${title}'`, 15);
        must((await page.run(words('[data-invite=way]'))).length > 20, 'It does not say what to do.');
        must(await page.run(`${state('empty')} && document.activeElement.dataset.invite === 'title'`), 'The message does not have the focus.');
      });
    }
    await check('P2 a picture that is no room', async () => {
      await page.run(give(`${painted(1100, 860, 'a.png', 'image/png')} return file;`));
      await page.until(state('answered'));
      const title = await page.run(words('[data-say=title]'));
      must(title === 'This does not look like a room.', `It said: ${title}`);
    });
    await check('P2 a link instead of a photo', async () => {
      await page.run("(() => { const clipboardData = new DataTransfer(); clipboardData.setData('text/plain', 'https://example.com/a.jpg'); document.dispatchEvent(new ClipboardEvent('paste', { clipboardData, bubbles: true })); })()");
      await page.until(`${words('[data-say=trouble]')}.startsWith('That was a link')`, 5);
    });
  });

  await visit(browser, 'check/', {}, async (page, host, go) => {
    await check('P2 a reader that did not load, and the second try', async () => {
      host.fails = /\.onnx$/;
      await go();
      await page.until(`${words('[data-loading]')}.startsWith('The reader did not load')`);
      await page.choose(photo);
      await page.until(state('stuck'));
      host.fails = null;
      await page.run("document.querySelector('[data-again]').click()");
      return page.until(answered(''));
    });
  });

  await visit(browser, 'check/', {}, async (page, _, go) => {
    await check('P3 from the first Tab to an answer without a mouse', async () => {
      await go();
      await page.until(READY);
      const at = () => page.run("(({ activeElement: it }) => it.dataset.example || it.dataset.choose || it.textContent.trim())(document)");
      const passed = [];
      for (let i = 0; i < 9 && passed.at(-1) !== 'loft'; i++) { await page.key('Tab'); passed.push(await at()); }
      must(passed.at(-1) === 'loft', `Tab went through ${passed.join(' > ')}`);
      await page.key('Enter');
      await page.until(answered(''));
      must(await page.run("document.activeElement.dataset.say === 'title'"), 'The answer does not have the focus.');
      const lens = () => page.run("Number(document.querySelector('.lens input').value)"), before = await lens();
      await page.run("document.querySelector('.lens input').focus()");
      await page.key('ArrowRight');
      await pause(400);
      must(await lens() > before, 'The arrow key did not turn the ring.');
      return passed.join(' > ');
    });
  });

  await visit(browser, 'check/', { width: 390, height: 844, touch: true }, async (page, _, go) => {
    await check('P3 a finger turns the ring', async () => {
      await go();
      await page.until(READY);
      await page.choose(photo);
      await page.until(answered(''));
      await pause(1500);
      const lens = () => page.run("Number(document.querySelector('.lens input').value)"), before = await lens();
      const { x, y } = await page.run("(({ x, y, width, height }) => ({ x: x + width * 0.75, y: y + height * 0.7 }))(document.querySelector('.lens').getBoundingClientRect())");
      await page.swipe({ x, y }, { x: x - 90, y });
      await pause(900);
      const after = await lens();
      must(after > before, `It stayed at ${before}, then ${after}`);
      return `${before} to ${after} mm`;
    });
  });

  await visit(browser, 'check/', { calm: true }, async (page, _, go) => {
    await check('P3 reduced motion: an answer, and nothing that moves by itself', async () => {
      await go();
      await page.until(READY);
      await page.choose(photo);
      await page.until(answered(''));
      const moving = await page.run("document.getAnimations().filter((one) => one.playState === 'running' && one.effect.getComputedTiming().duration > 10).length");
      must(moving === 0, `${moving} animations run`);
    });
  });

  for (const calm of [false, true]) {
    await visit(browser, '', { calm }, async (page, _, go) => {
      await check(`P3 from the landing page to the checker and back${calm ? ', with reduced motion' : ''}`, async () => {
        await page.send('Page.addScriptToEvaluateOnNewDocument', { source: `addEventListener('pagereveal', ({ viewTransition }) => {
          window.blend = viewTransition ? 'offered' : 'none';
          viewTransition?.ready.then(() => { window.blend = 'done'; }, (reason) => { window.blend = String(reason); });
        });` });
        await go();
        await page.until(is('drawn'));
        await page.run("document.querySelector('.start .button').click()");
        const blend = await page.until("location.pathname.endsWith('/check/') && window.blend !== 'offered' && window.blend", 20);
        must(blend === (calm ? 'none' : 'done'), `The pages should ${calm ? 'change at once' : 'blend'}: ${blend}`);
        await page.until(READY);
        await page.run('history.back()');
        await page.until(`!location.pathname.endsWith('/check/') && ${is('drawn')} && !${is('flying')}`, 20);
        await page.until("[...document.querySelectorAll('.stage-wall > *')].every((part) => getComputedStyle(part).opacity > 0.9)", 5); // The words are back.
        must(page.faults.length === 0, page.faults.join('\n      '));
        return await page.run("performance.getEntriesByType('navigation')[0].type") === 'navigate' ? 'the browser had kept the page' : 'the page loaded again';
      });
    });
  }

  await visit(browser, '', {}, async (page, _, go) => {
    await check('P3 a way to the checker that is stopped halfway leads back', async () => {
      await go();
      await page.until(is('drawn'));
      await page.send('Fetch.enable', { patterns: [{ urlPattern: '*/check/' }] }); // The checker never comes.
      await page.run("document.querySelector('.start .button').click()");
      await pause(1000);
      await page.send('Page.stopLoading');
      await page.until(`${is('drawn')} && !${is('flying')}`, 10);
    });
  });

  await visit(browser, '', { width: 390, height: 844, touch: true }, async (page, _, go) => {
    await check('P3 a turned phone stays at its chapter, and so does a page zoomed until no 3D fits', async () => {
      const chapter = `[...document.querySelectorAll('.chapter')].find((one) => one.getBoundingClientRect().bottom > innerHeight / 2)?.id`;
      await go();
      await page.until(is('drawn'));
      // The page hears of a scroll one frame later. A phone turned before that would be a turn from the top of the page.
      await page.run(`new Promise((heard) => {
        addEventListener('scroll', () => heard(), { once: true });
        const { offsetTop, offsetHeight } = document.querySelector('#read');
        scrollTo({ top: offsetTop + (offsetHeight - innerHeight) / 2, behavior: 'instant' });
      })`);
      for (const [width, height] of [[844, 390], [390, 844], [195, 422]]) {
        await page.size(width, height);
        await pause(400);
        const now = await page.run(chapter);
        must(now === 'read', `At ${width} by ${height} it went from "read" to "${now}"`);
      }
      must(!await page.run(is('live')), 'The 3D still runs in a window that has no room for it.');
    });
  });

  await visit(browser, 'check/', {}, async (page, _, go) => {
    await check('P3 a click while the photo is being hung is not lost', async () => {
      await page.send('Page.setInterceptFileChooserDialog', { enabled: true });
      await go();
      await page.until(READY);
      await page.run("document.querySelector('[data-example]').click()");
      await page.until(state('reading'));
      must(await page.run('document.activeViewTransition !== null'), 'Nothing was moving.');
      await page.click('.top [data-choose]');
      await pause(300);
      must(page.choosing, 'The window for choosing a file did not open.');
    });
  });

  await visit(browser, '', {}, async (page, host) => {
    await check('every link on both pages leads somewhere', async () => {
      const links = new Set();
      for (const path of ['', 'check/']) {
        await page.goto(host.at + path);
        await page.until("document.readyState === 'complete' && document.querySelector('a[href]') !== null");
        const dead = await page.run(`Promise.all([...document.querySelectorAll('a[href]')].map(async ({ href }) => {
          const [address, part] = href.split('#'), here = address === location.href.split('#')[0];
          const found = here ? !part || document.getElementById(part) : (await fetch(address)).ok;
          return [href, Boolean(found)];
        })).then((all) => { window.links = all.map(([href]) => href); return all.filter(([, found]) => !found).map(([href]) => href); })`);
        must(dead.length === 0, `Nothing at ${dead.join(', ')}`);
        for (const link of await page.run('window.links')) links.add(link);
      }
      return `${links.size} links`;
    });
  });

  /** Which headings and paragraphs inside `where` can be seen, and which not. */
  const texts = (where) => `(() => {
    const seen = (one) => one.getBoundingClientRect().height > 0 && one.checkVisibility({ opacityProperty: true, visibilityProperty: true });
    const all = [...document.querySelectorAll('${where} :is(h1, h2, p)')].filter((one) => one.textContent.trim() && !one.closest('noscript, [hidden]'));
    const said = (some) => some.map((one) => one.textContent.trim().slice(0, 30));
    return { seen: said(all.filter(seen)), unseen: said(all.filter((one) => !seen(one))) };
  })()`;
  for (const [what, files] of [['3D part', /assets\/(live|studio|three|tools)/], ['script', /\.js$/]]) {
    await visit(browser, '', {}, async (page, host, go) => {
      await check(`P4 the landing page is readable when its ${what} cannot load`, async () => {
        host.fails = files;
        await go();
        await page.until(`document.readyState === 'complete' && !${is('live')}`, 15);
        const { seen, unseen } = await page.run(texts('main'));
        must(unseen.length === 0, `Not to be seen: ${unseen.join(' | ')}`);
        return `${seen.length} texts`;
      });
    });
  }
  await visit(browser, 'check/', {}, async (page, host, go) => {
    await check('P4 the checker says so when its script cannot load, and shows no button that does nothing', async () => {
      host.fails = /assets\/check-.*\.js$/;
      await go();
      await page.until(`document.readyState === 'complete' && !${is('live')}`, 15);
      const { seen } = await page.run(texts('main')), dead = await page.run("[...document.querySelectorAll('button')].filter((one) => one.checkVisibility()).map((one) => one.textContent.trim())");
      must(seen[0]?.startsWith('This page did not load'), `It shows ${seen.join(' | ')}`);
      must(dead.length === 0, `Dead buttons: ${dead.join(', ')}`);
      host.fails = null;
      await page.run("document.querySelector('.unable a').click()");
      await page.until(READY);
    });
  });
  await visit(browser, 'check/', {}, async (page, host, go) => {
    await check('P4 the checker answers while its 3D part is still on its way', async () => {
      host.holds = /assets\/(three|studio|tools|bench|miniature)/;
      await go();
      await page.until(`${words('[data-loading]')} === 'Ready.'`);
      await page.choose(photo);
      const lens = await page.until(answered(''));
      must(await page.run(words('[data-loading]')) === 'Ready.', 'The 3D part was not held back, so this proves nothing.');
      host.holds = null;
      await page.until(READY);
      return lens;
    });
  });
  for (const [width, height] of [[1440, 900], [390, 844], [844, 390]]) {
    await visit(browser, '', { width, height, touch: width < 900, calm: true }, async (page, host, go) => {
      await check(`P4 before the script arrives, the photo and its headline are in place at ${width} by ${height}`, async () => {
        const lines = `[...document.querySelectorAll('.sign span')].flatMap((line) => {
          const letters = document.createRange();
          letters.selectNodeContents(line);
          const { x, y, width, height } = letters.getBoundingClientRect();
          return [x, y, width, height];
        })`;
        host.holds = /\.js$/;
        await go();
        await page.until("document.querySelector('.stage-wall .photo img').naturalWidth > 0 && document.fonts.check('20px \"Science Gothic Variable\"')", 15);
        const menu = "[...document.querySelectorAll('.top :is(a, button)')].filter((one) => one.checkVisibility({ visibilityProperty: true })).map((one) => one.textContent.trim()).join(', ')";
        const early = await page.run(lines), first = await page.run(menu), { seen } = await page.run(texts('.stage'));
        must(seen[0].startsWith('Is this room') && seen.length <= 4, `On top of each other: ${seen.join(' | ')}`);
        host.holds = null;
        await page.until(is('drawn'));
        await pause(300);
        const late = await page.run(lines), moved = Math.max(...late.map((value, i) => Math.abs(value - early[i])));
        must(moved < 2, `It jumped by ${moved.toFixed(1)} pixels: ${early.map(Math.round)}, then ${late.map(Math.round)}`);
        const then = await page.run(menu);
        must(first === then, `The menu was ${first}, then ${then}`);
        return `it moved by ${moved.toFixed(2)} pixels`;
      });
    });
  }
  for (const [width, height] of [[1440, 900], [390, 844]]) {
    await visit(browser, '', { width, height, touch: width < 900, text: 32 }, async (page, host, go) => {
      await check(`P4 with text at twice the size everything can be read and used at ${width} by ${height}`, async () => {
        const fits = async (what) => { const wide = await page.run('document.documentElement.scrollWidth'); must(wide <= width, `${what} is ${wide} pixels wide`); };
        await go();
        await page.until("document.readyState === 'complete' && document.fonts.status === 'loaded'");
        must(!await page.run(is('live')), 'The words stand in 3D places that are too small for them.');
        const { unseen } = await page.run(texts('main'));
        must(unseen.length === 0, `Not to be seen: ${unseen.join(' | ')}`);
        await fits('The landing page');
        await page.goto(host.at + 'check/');
        await page.until(READY);
        await page.choose(photo);
        await page.until(answered(''));
        await pause(1500);
        await fits('The checker');
        await page.click('[data-undo]');
        await page.until("document.querySelector('[data-undo]').textContent === 'Show it as sent'", 5);
      });
    });
  }
  await visit(browser, '', { scripts: false }, async (page, _, go) => {
    await check('P4 the landing page is readable without scripts', async () => {
      await go();
      await pause(1500);
      const { root } = await page.send('DOM.getDocument');
      const { nodeId } = await page.send('DOM.querySelector', { nodeId: root.nodeId, selector: 'main h1' });
      const { model } = await page.send('DOM.getBoxModel', { nodeId });
      must(model.width > 100 && model.height > 20, `The title is ${model.width} by ${model.height}`);
    });
  });
} finally {
  await browser.close();
}

const plain = await openBrowser({ without3d: true });
try {
  await visit(plain, 'check/', {}, async (page, _, go) => {
    await check('P4 the checker answers without 3D', async () => {
      await go();
      await page.until(READY);
      await page.choose(photo);
      return page.until(answered(''));
    });
  });
} finally {
  await plain.close();
}

console.log(failed ? `\n${failed} failed.` : '\nAll fine.');
process.exit(failed ? 1 : 0);

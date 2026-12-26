/** The landing page: the scroll and the lens ring go in, one pose of the scene comes out. */
import '../styles/landing.css';
import { examples } from '../../../contract/readings.json';
import { lensWords } from '../lib/words.ts';
import { readLook } from '../scene/look.ts';
import type { Stage } from '../scene/stage.ts';
import { type Box, CHAPTERS, NORMAL, PHONE_SHAPE, type Pose, ROOM, type Reading, clamp, during, ease, mixRatio, poseAt, scrollAt, timeAt, toTheWall, wallOf } from '../scene/story.ts';
import { type Ring, ringOf } from '../ui/ring.ts';
import { passClicksOn } from '../ui/through.ts';
import { chartOn } from './chart.ts';
import { marksOver } from './marks.ts';
import { Pace } from './pace.ts';
import { type Page, chapterOf, measure } from './page.ts';

const root = document.documentElement;
const find = <T extends HTMLElement>(what: string) => document.querySelector<T>(what)!;
const canvas = find<HTMLCanvasElement>('#scene'), sign = find('.sign'), top = find('.top'), lead = find('[data-lens-words]'), answers = find('[data-answers]');
const stages = CHAPTERS.map((name) => chapterOf(name).querySelector<HTMLElement>('.stage'));
const words = stages.map((stage) => [...(stage?.querySelectorAll<HTMLElement>('.words, .start, .lead') ?? [])]);
const tags = { room: find('[data-tag="room"]'), bed: find('[data-tag="bed"]'), pull: find('[data-tag="pull"]') };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
/** The smallest window that has room for a stage. A visitor can also zoom in until it has none. */
const room = matchMedia(root.dataset.stage!);
/** The headline is painted on a wall this many units wide, and stands just above the headboard. */
const SIGN = { width: 1000, foot: 448, largest: 102, gap: 14 };
/** What the model says about the real photo on the back of the drawn one. */
const { lens: [lens, low, high], first_shape: guess } = examples.kitchen, reading: Reading = { lens, low, high };
const marks = marksOver(document.querySelector('.marks')!, guess);

const PROOF = CHAPTERS.indexOf('proof'), LAST = CHAPTERS.length - 1;

let page: Page = measure(canvas, reading);
let stage: Stage | undefined;
let screen = devicePixelRatio, pace = new Pace(Math.min(screen, 2));
/** What the visitor asks for, and what is on the screen a short moment later. */
const asked = { time: 0, lens: NORMAL, dial: reading }, shown = { ...asked };
let running = false, flying = false, before = 0, touched = false;
/** The chart works without the 3D too. */
const chart = chartOn(chapterOf('proof'), (picked) => { asked.dial = picked; wake(); });

function start() {
  if (!root.classList.contains('live')) return;
  const ring = ringOf(find('.stage-wall .lens'), {
    radius: () => page.layout.chapters[0].barrel!.width / 2,
    calm: () => calm.matches,
    words: lensWords,
    turned(lens) {
      touched = true;
      asked.lens = shown.lens = lens; // Straight to the finger, with no lag.
      wake();
    },
  });
  addEventListener('scroll', () => { readScroll(); wake(); }, { passive: true });
  new ResizeObserver(remeasure).observe(document.body);
  addEventListener('resize', reshape);
  void document.fonts.ready.then(remeasure);
  calm.addEventListener('change', wake);
  room.addEventListener('change', giveUp);
  document.addEventListener('focusin', bringIntoView);
  for (const link of document.querySelectorAll<HTMLAnchorElement>('a.button')) link.addEventListener('click', leave);
  addEventListener('pageshow', ({ persisted }) => { if (persisted) comeBack(); });
  window.navigation?.addEventListener('navigateerror', comeBack); // Loading was stopped: we are still here.
  fitSign();
  readScroll();
  Object.assign(shown, asked);
  show(poseNow());
  // After the first paint, so the words never wait for it.
  requestAnimationFrame(() => setTimeout(() => void open(ring).catch(giveUp)));
}

async function open(ring: Ring) {
  const { openStage } = await import('./live.ts');
  const opened = await openStage(canvas, readLook(), './set/', poseNow);
  opened.resize(page.layout.width, page.layout.height, pace.density);
  canvas.addEventListener('webglcontextlost', giveUp);
  stage = opened;
  show(poseNow());
  root.classList.add('drawn');
  remeasure();
  void opened.back('./examples/kitchen.webp').then(wake);
  if (innerWidth * pace.density > 900) void opened.sharpen('./set/').then(wake);
  if (!calm.matches && scrollY < 40) setTimeout(() => openingMove(ring), 700);
}

/** 3D is missing or broke, or the window became too small for it. The page goes on as an article with pictures, at the same chapter. */
function giveUp(reason: unknown) {
  if (reason instanceof Error) console.warn('The page goes on without 3D.', reason);
  const chapter = sceneAt(asked.time);
  stage = undefined;
  root.classList.remove('live', 'drawn');
  chart.land(1);
  for (const line of [sign, ...words.flat()]) line.removeAttribute('style'); // Back to where the article has them.
  if (chapter > 0) chapterOf(CHAPTERS[chapter]).scrollIntoView();
}

/** Once, on arrival: the lens turns to its widest and back, and the wall runs away and returns. */
function openingMove(ring: Ring) {
  const began = performance.now(), away = 1300, rest = 500, back = 1500;
  const step = (stamp: number) => {
    if (touched) return;
    if (scrollY > 40) { // Whoever moves on finds the lens as it was.
      asked.lens = NORMAL;
      ring.set(NORMAL);
      return wake();
    }
    const t = stamp - began, out = t < away + rest ? ease(t / away) : 1 - ease((t - away - rest) / back);
    asked.lens = shown.lens = mixRatio(NORMAL, 13, out);
    ring.set(asked.lens);
    wake();
    if (t < away + rest + back) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

/** To the checker. The far wall comes to us, and the checker starts in front of it. */
function leave(this: HTMLAnchorElement, event: MouseEvent) {
  if (!stage || calm.matches || flying || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  root.classList.add('flying', 'away');
  fly((t) => t, () => location.assign(this.href));
}

/** Back from the checker, to a page that the browser had kept at the wall, or never away from it: the camera backs away to where it came from. */
function comeBack() {
  if (!flying) return;
  root.classList.remove('away');
  fly((t) => 1 - t, () => {
    flying = false;
    root.classList.remove('flying');
    wake();
  });
}

function fly(share: (t: number) => number, then: () => void) {
  flying = touched = true; // The opening move is over, too.
  const here = poseNow(), began = performance.now();
  const step = (stamp: number) => {
    const t = clamp((stamp - began) / 560);
    show(toTheWall(here, share(1 - (1 - t) ** 3), page.layout));
    if (t < 1 && stage) requestAnimationFrame(step);
    else then();
  };
  requestAnimationFrame(step);
}

function readScroll() { asked.time = timeAt(scrollY, page.tops, page.ends); }

/** The chapter on the screen at a moment of the story. */
const sceneAt = (time: number) => Math.min(LAST, Math.floor((time + 0.5) / 2));

/** A turned phone or another window size gives the chapters other heights. The visitor stays at the same moment of the story. */
function reshape() {
  const { time } = asked, { tops } = page;
  remeasure();
  if (page.tops.every((top, i) => top === tops[i])) return; // Only the address bar came or went.
  scrollTo({ top: scrollAt(time, page.tops, page.ends), behavior: 'instant' });
  readScroll();
}

function remeasure() {
  if (!root.classList.contains('live')) return;
  page = measure(canvas, reading);
  fitSign();
  if (screen !== devicePixelRatio) { // Zoomed, or moved to another screen.
    screen = devicePixelRatio;
    pace = new Pace(Math.min(screen, 2));
  }
  stage?.resize(page.layout.width, page.layout.height, pace.density);
  readScroll();
  wake();
}

function wake() {
  if (running || flying || !root.classList.contains('live')) return;
  running = true;
  before = performance.now();
  requestAnimationFrame(frame);
}

function frame(stamp: number) {
  if (stage && pace.next(stamp - before)) stage.resize(page.layout.width, page.layout.height, pace.density);
  const step = clamp(stamp - before, 0, 50);
  before = stamp;
  const follow = calm.matches ? 1 : 1 - Math.exp(-step / 90);
  shown.time += (asked.time - shown.time) * follow;
  shown.lens = mixRatio(shown.lens, asked.lens, follow);
  const { dial } = shown, turned = (part: keyof Reading) => mixRatio(dial[part], asked.dial[part], follow);
  shown.dial = { lens: turned('lens'), low: turned('low'), high: turned('high') };
  const off = Math.max(Math.abs(asked.lens - shown.lens), ...(['lens', 'low', 'high'] as const).map((part) => Math.abs(asked.dial[part] - shown.dial[part])));
  const close = Math.abs(asked.time - shown.time) < 2e-4 && off < 2e-3;
  if (close) Object.assign(shown, asked);
  show(poseNow());
  running = !close && !flying;
  if (running) requestAnimationFrame(frame);
}

/** Without motion each chapter has two still views, and the moves between chapters are cuts. The last view lies ready under the results. */
function storyTime() {
  if (!calm.matches) return shown.time;
  const from = Math.floor(shown.time / 2) * 2, left = shown.time - from;
  return from + (left < 0.5 ? 0 : left < (from === 2 * PROOF ? 1.001 : 1.5) ? 1 : 2);
}

function poseNow(): Pose {
  const { layout, dial } = page;
  layout.chapters[PROOF].barrel = { ...dial, y: dial.y - scrollY };
  layout.dial = shown.dial;
  return poseAt(storyTime(), shown.lens, layout);
}

function show(pose: Pose) {
  const time = storyTime(), scene = sceneAt(time);
  stage?.draw(pose);

  const wall = wallOf(pose);
  sign.style.transform = `translate(${wall.x}px, ${wall.y}px) scale(${wall.width / SIGN.width})`;
  sign.style.opacity = String(1 - during(time, 1, 1.3));
  if (scene === LAST) paintOnWall(wall);

  stages.forEach((place, i) => {
    if (!place) return;
    // Negative while it is still to come, positive once it has passed. Zero while it stands.
    const away = Math.min(0, time - 2 * i) + Math.max(0, time - 2 * i - 1);
    place.classList.toggle('here', Math.abs(away) < 0.5);
    for (const line of words[i]) {
      line.style.setProperty('--shown', String(1 - ease(Math.abs(away) / 0.42)));
      line.style.setProperty('--away', String(-away * 90));
    }
  });
  marks.draw(pose);
  chart.land(clamp((time - 2 * PROOF + 0.62) / 0.6)); // While the results come up, every dot leaves the line.
  answers.style.setProperty('--told', String(pose.told));
  lead.textContent = lensWords(shown.lens);
  top.classList.toggle('over-photo', time < 1.2);
  const over = scrollY + top.offsetHeight; // The menu needs a ground of its own where a photo or the page passes under it.
  top.classList.toggle('solid', (time > 2 * PROOF - 1 && over < page.tops[LAST]) || scrollY > page.ends[LAST] + 40);
  root.style.setProperty('--logo-wall', String(clamp(pose.lens / NORMAL, 0.7, 1.25)));
  tagAt(tags.room, pose.roomLine * pose.studio, `${(ROOM.depth * pose.depth).toFixed(1)} m`, () => stage!.spotOfRoom(pose));
  tagAt(tags.bed, pose.bedLine * pose.studio, `${(2 * pose.depth).toFixed(1)} m`, () => stage!.spotOfBed(pose));
  const { print } = pose;
  tagAt(tags.pull, pose.caliper, `${(print.width / print.height / PHONE_SHAPE).toFixed(2)} times as wide`,
    () => ({ x: print.x + print.width / 2, y: print.y + print.height + pose.border + 26 }));
}

/** The closing words are on the far wall too. They stand still once the wall fills the screen. */
function paintOnWall(wall: Box) {
  const [words] = stages[LAST]!.querySelectorAll<HTMLElement>('.words');
  const end = wallOf(poseAt(2 * CHAPTERS.length, NORMAL, page.layout)), grown = wall.width / end.width;
  const left = words.offsetLeft, up = words.offsetTop;
  words.style.transform = `translate(${wall.x + (left - end.x) * grown - left}px, ${wall.y + (up - end.y) * grown - up}px) scale(${grown})`;
}

/** The largest headline that fits between the menu and the headboard, in the wall's own units. */
function fitSign() {
  const wall = wallOf(poseAt(0, NORMAL, page.layout)), scale = wall.width / SIGN.width;
  const roof = parseFloat(getComputedStyle(top).getPropertyValue('--roof')) || top.offsetHeight; // Sideways the headline stands beside the name, not under it.
  const free = SIGN.foot - (Math.max(wall.y, roof) - wall.y) / scale - SIGN.gap;
  sign.style.setProperty('--sign-size', `${clamp(free / 3, 40, SIGN.largest)}px`);
  sign.style.setProperty('--sign-foot', `${SIGN.foot}px`);
}

function tagAt(tag: HTMLElement, seen: number, text: string, where: () => { x: number; y: number }) {
  const visible = stage && seen > 0.6;
  tag.style.opacity = String(visible ? ease((seen - 0.6) / 0.4) : 0);
  if (!visible) return;
  if (tag.textContent !== text) tag.textContent = text;
  const { x, y } = where();
  tag.style.transform = `translate(${x}px, ${y}px) translate(-50%, -50%)`;
}

/** Someone who tabs to a button in a chapter that is not on the screen is taken there. */
function bringIntoView(event: FocusEvent) {
  const i = stages.findIndex((place) => place?.contains(event.target as Node));
  if (i >= 0 && !stages[i]!.classList.contains('here')) scrollTo({ top: page.tops[i], behavior: 'instant' });
}

passClicksOn();
start();

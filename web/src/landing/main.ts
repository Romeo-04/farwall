/** The landing page: the scroll and the lens ring go in, one pose of the scene comes out. */
import '../styles/landing.css';
import { lensWords } from '../lib/words.ts';
import { readLook } from '../scene/look.ts';
import type { Stage } from '../scene/stage.ts';
import { type Box, CHAPTERS, NORMAL, PHONE_SHAPE, type Pose, ROOM, clamp, during, ease, mixRatio, poseAt, timeAt, wallOf } from '../scene/story.ts';
import { type Ring, ringOf } from '../ui/ring.ts';
import { marksOver } from './marks.ts';
import { type Page, chapterOf, measure } from './page.ts';

const root = document.documentElement;
const find = <T extends HTMLElement>(what: string) => document.querySelector<T>(what)!;
const canvas = find<HTMLCanvasElement>('#scene'), sign = find('.sign'), top = find('.top'), lead = find('[data-lens-words]'), answers = find('[data-answers]');
const stages = CHAPTERS.map((name) => chapterOf(name).querySelector<HTMLElement>('.stage'));
const words = stages.map((stage) => [...(stage?.querySelectorAll<HTMLElement>('.words, .start, .lead') ?? [])]);
const tags = { room: find('[data-tag="room"]'), bed: find('[data-tag="bed"]'), pull: find('[data-tag="pull"]') };
const calm = matchMedia('(prefers-reduced-motion: reduce)');
/** The headline is painted on a wall this many units wide, and stands just above the headboard. */
const SIGN = { width: 1000, foot: 448, largest: 102, gap: 14 };
const reading = { lens: 26, low: 23, high: 29, guess: 1.3 };
const marks = marksOver(document.querySelector('.marks')!, reading.guess);

let page: Page = measure(canvas, reading);
let stage: Stage | undefined;
let density = Math.min(devicePixelRatio, 2);
/** What the visitor asks for, and what is on the screen a short moment later. */
const asked = { time: 0, lens: NORMAL }, shown = { time: 0, lens: NORMAL };
let running = false, before = 0, touched = false;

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
  addEventListener('resize', remeasure);
  void document.fonts.ready.then(remeasure);
  calm.addEventListener('change', wake);
  document.addEventListener('focusin', bringIntoView);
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
  opened.resize(page.layout.width, page.layout.height, density);
  canvas.addEventListener('webglcontextlost', giveUp);
  stage = opened;
  show(poseNow());
  root.classList.add('drawn');
  remeasure();
  if (innerWidth * density > 900) void opened.sharpen('./set/').then(wake);
  if (!calm.matches && scrollY < 40) setTimeout(() => openingMove(ring), 700);
}

/** 3D is missing or broke. The page goes on as an article with pictures. */
function giveUp(reason: unknown) {
  if (reason instanceof Error) console.warn('The page goes on without 3D.', reason);
  stage = undefined;
  root.classList.remove('live', 'drawn');
  for (const line of [sign, ...words.flat()]) line.removeAttribute('style'); // Back to where the article has them.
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

function readScroll() { asked.time = timeAt(scrollY, page.tops, page.ends); }

function remeasure() {
  if (!root.classList.contains('live')) return;
  page = measure(canvas, reading);
  fitSign();
  density = Math.min(devicePixelRatio, density < devicePixelRatio ? density : 2);
  stage?.resize(page.layout.width, page.layout.height, density);
  readScroll();
  wake();
}

function wake() {
  if (running || !root.classList.contains('live')) return;
  running = true;
  before = performance.now();
  requestAnimationFrame(frame);
}

function frame(stamp: number) {
  const step = clamp(stamp - before, 0, 50);
  before = stamp;
  const follow = calm.matches ? 1 : 1 - Math.exp(-step / 90);
  shown.time += (asked.time - shown.time) * follow;
  shown.lens *= (asked.lens / shown.lens) ** follow;
  const close = Math.abs(asked.time - shown.time) < 2e-4 && Math.abs(asked.lens - shown.lens) < 2e-3;
  if (close) Object.assign(shown, asked);
  show(poseNow());
  running = !close;
  if (running) requestAnimationFrame(frame);
}

/** Without motion each chapter has two still views, and the moves between chapters are cuts. */
const storyTime = () => calm.matches ? Math.floor(shown.time / 2) * 2 + (shown.time % 2 < 0.5 ? 0 : shown.time % 2 < 1.5 ? 1 : 2) : shown.time;
const poseNow = (): Pose => poseAt(storyTime(), shown.lens, page.layout);

function show(pose: Pose) {
  const time = storyTime(), scene = Math.min(CHAPTERS.length - 1, Math.floor((time + 0.5) / 2));
  stage?.draw(pose);

  const wall = wallOf(pose);
  sign.style.transform = `translate(${wall.x}px, ${wall.y}px) scale(${wall.width / SIGN.width})`;
  sign.style.opacity = String(1 - during(time, 1, 1.3));
  if (scene === CHAPTERS.length - 1) paintOnWall(wall);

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
  answers.style.setProperty('--told', String(pose.told));
  lead.textContent = lensWords(shown.lens);
  top.classList.toggle('over-photo', time < 1.2);
  top.classList.toggle('solid', CHAPTERS[scene] === 'proof' || scrollY > page.ends[CHAPTERS.length - 1] + 40);
  root.style.setProperty('--logo-wall', String(clamp(pose.lens / NORMAL, 0.7, 1.25)));
  tagAt(tags.room, pose.roomLine * pose.studio, `${(ROOM.depth * pose.depth).toFixed(1)} m`, () => stage!.spotOfRoom(pose));
  tagAt(tags.bed, pose.bedLine * pose.studio, `${(2 * pose.depth).toFixed(1)} m`, () => stage!.spotOfBed(pose));
  const { print } = pose;
  tagAt(tags.pull, pose.caliper, `${(print.width / print.height / PHONE_SHAPE).toFixed(2)} times as wide`,
    () => ({ x: print.x + print.width / 2, y: print.y + print.height + pose.border + 26 }));
}

/** The closing words are on the far wall too. They stand still once the wall fills the screen. */
function paintOnWall(wall: Box) {
  const [words] = stages[CHAPTERS.length - 1]!.querySelectorAll<HTMLElement>('.words');
  const end = wallOf(poseAt(2 * CHAPTERS.length, NORMAL, page.layout)), grown = wall.width / end.width;
  const left = words.offsetLeft, up = words.offsetTop;
  words.style.transform = `translate(${wall.x + (left - end.x) * grown - left}px, ${wall.y + (up - end.y) * grown - up}px) scale(${grown})`;
}

/** The largest headline that fits between the menu and the headboard, in the wall's own units. */
function fitSign() {
  const wall = wallOf(poseAt(0, NORMAL, page.layout)), scale = wall.width / SIGN.width;
  const free = SIGN.foot - (Math.max(wall.y, top.offsetHeight) - wall.y) / scale - SIGN.gap;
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

start();

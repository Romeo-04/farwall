/**
 * The page's story as numbers: where everything is for any scroll position and any lens.
 * Nothing here draws or touches the page, so all of it can be tested.
 */
import { FRAME, NORMAL_LENS_MM, viewFromLens } from '../lib/geometry.ts';
import { PLACES } from '../lib/look.ts';

export interface Box { x: number; y: number; width: number; height: number }
export type Point = readonly [number, number, number];
/** The studio camera: metres, x right, y up, z toward us. The phone's eye is at x = 0, z = 0. */
export interface Shot { from: Point; to: Point; focal: number }

export interface Pose {
  /** The phone's lens in mm. It took the photo. */
  lens: number;
  /** The lens that the barrel's ring points at. */
  ring: number;
  /** Width divided by height of the photo when it was taken. */
  shape: number;
  /** How many times deeper the room is built than the real one. */
  depth: number;
  /** Where the photo lies on the screen. A box with another shape than `shape` shows a stretched photo. */
  print: Box;
  border: number;
  /** 0 = the photo of the room on this page, 1 = it has turned over and shows the real one on its back. */
  turned: number;
  /** 0 = only the page is behind the photo, 1 = the film set is there. */
  studio: number;
  /** 0 = the set is closed, 1 = the lid and the right wall are away. */
  opened: number;
  shot: Shot;
  /** The part of the screen the studio camera aims at. */
  set: Box;
  /** The lens barrel comes up from the lower edge of the screen. */
  barrel: Box;
  /** The marks beside the index line: how sure the reading is. Both ends sit on `ring` when there is none. */
  range: readonly [number, number];
  /** 0 = the caliper is off the screen, 1 = its jaws hold the photo. */
  caliper: number;
  /** How far the measuring lines are drawn: along the room, along the bed. */
  roomLine: number;
  bedLine: number;
  /** How clearly the pillows' first outlines show over the pulled photo. */
  outline: number;
  /** How many parts of the photo the model has looked at again. */
  looks: number;
  /** 0 = nothing answered yet, 1 = every answer is on the page. */
  told: number;
}

/** What the model said about one photo. */
export interface Reading { lens: number; low: number; high: number }

/** What the page's own layout decides, one per chapter, in screen pixels. */
export interface Boxes { print?: Box; set?: Box; barrel?: Box }
export interface Layout {
  width: number;
  height: number;
  chapters: Boxes[];
  reading: Reading;
  /** The test photo that is picked in the results. The lens shows it there. */
  dial?: Reading;
}

/** The baked room, in metres, and the height of the phone's eye. */
export const ROOM = { width: 2.9, depth: 3.4, height: 2.5 };
export const EYE = 1.35;

export const CHAPTERS = ['wall', 'set', 'rooms', 'pull', 'read', 'proof', 'close'] as const;
export type Chapter = (typeof CHAPTERS)[number];
export const NORMAL = NORMAL_LENS_MM;
export const WIDEST = 13;
export const LONGEST = 35;
/** The shape of a phone photo. */
export const PHONE_SHAPE = 4 / 3;
/** The model sees every photo in this frame. */
export const FRAME_SHAPE = FRAME.width / FRAME.height;
/** The model looks again at this many parts. */
export const LOOKS = PLACES.length;
/** How far the caliper pulls the photo. */
export const PULLED = 1.2;

export const clamp = (value: number, low = 0, high = 1) => Math.min(high, Math.max(low, value));
/** Slow at both ends. */
export const ease = (t: number) => { const x = clamp(t); return x * x * x * (x * (x * 6 - 15) + 10); };
/** The eased part of `t` between two moments. */
export const during = (t: number, from: number, to: number) => ease((t - from) / (to - from));
export const mix = (a: number, b: number, t: number) => a + (b - a) * t;
/** Lenses and depths double and halve, so they blend by ratio. */
export const mixRatio = (a: number, b: number, t: number) => a * (b / a) ** t;

const mixBox = (a: Box, b: Box, t: number): Box => ({
  x: mix(a.x, b.x, t), y: mix(a.y, b.y, t), width: mix(a.width, b.width, t), height: mix(a.height, b.height, t),
});
const mixPoint = (a: Point, b: Point, t: number): Point => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];

export function blend(a: Pose, b: Pose, t: number): Pose {
  if (t <= 0) return a;
  if (t >= 1) return b;
  return {
    lens: mixRatio(a.lens, b.lens, t), ring: mixRatio(a.ring, b.ring, t), shape: mixRatio(a.shape, b.shape, t), depth: mixRatio(a.depth, b.depth, t),
    print: mixBox(a.print, b.print, t), border: mix(a.border, b.border, t), turned: mix(a.turned, b.turned, t),
    studio: mix(a.studio, b.studio, t), opened: mix(a.opened, b.opened, t),
    shot: { from: mixPoint(a.shot.from, b.shot.from, t), to: mixPoint(a.shot.to, b.shot.to, t), focal: mixRatio(a.shot.focal, b.shot.focal, t) },
    set: mixBox(a.set, b.set, t), barrel: mixBox(a.barrel, b.barrel, t),
    range: [mixRatio(a.range[0], b.range[0], t), mixRatio(a.range[1], b.range[1], t)],
    caliper: mix(a.caliper, b.caliper, t), roomLine: mix(a.roomLine, b.roomLine, t), bedLine: mix(a.bedLine, b.bedLine, t),
    outline: mix(a.outline, b.outline, t), looks: mix(a.looks, b.looks, t), told: mix(a.told, b.told, t),
  };
}

/** Where the far wall is on the screen. The headline is painted on it. */
export function wallOf({ lens, shape, depth, print }: Pose): Box {
  const view = viewFromLens(lens, shape), away = ROOM.depth * depth;
  const across = print.width / (2 * view.tanX * away), updown = print.height / (2 * view.tanY * away);
  return {
    x: print.x + print.width / 2 - (ROOM.width / 2) * across, y: print.y + print.height / 2 - (ROOM.height - EYE) * updown,
    width: ROOM.width * across, height: ROOM.height * updown,
  };
}

const SHOTS = {
  /** Just behind the phone. The photo covers the screen here, so the start of the move is never seen. */
  behind: { from: [0, 1.5, 3.2], to: [0, 1.2, -1.8], focal: 26 },
  above: { from: [5.4, 5.4, 6.0], to: [0.1, 0.86, -1.5], focal: 54 },
  long: { from: [7.6, 6.8, 6.4], to: [0.1, 0.5, -3.1], focal: 50 },
} satisfies Record<string, Shot>;

/** The camera steps back as the room gets deeper, so the whole set stays in the picture. */
function shotOf(depth: number): Shot {
  const { above, long } = SHOTS, grown = Math.log2(depth);
  return { from: mixPoint(above.from, long.from, grown), to: mixPoint(above.to, long.to, grown), focal: mixRatio(above.focal, long.focal, grown) };
}

/** The open set alone on a screen, built `depth` times as deep and photographed with this lens. The checker shows it beside a reading. */
export function modelOf(depth: number, lens: number, screen: Pick<Box, 'width' | 'height'>): Pose {
  const layout: Layout = { ...screen, chapters: [], reading: { lens, low: lens, high: lens } };
  return { ...poseOf('rooms', 1, lens, layout), lens, depth, shot: shotOf(depth), bedLine: 0 };
}

/** The box, trimmed to a shape and kept in the middle. */
export function fit(box: Box, shape: number): Box {
  const width = Math.min(box.width, box.height * shape), height = width / shape;
  return { x: box.x + (box.width - width) / 2, y: box.y + (box.height - height) / 2, width, height };
}

/** The screen at a moment inside one chapter. `t` runs from 0 to 1 while the chapter stands still. */
export function poseOf(chapter: Chapter, t: number, lens: number, layout: Layout): Pose {
  const boxes = layout.chapters[CHAPTERS.indexOf(chapter)] ?? {};
  const screen: Box = { x: 0, y: 0, width: layout.width, height: layout.height };
  const print = boxes.print ?? screen;
  const away: Box = { x: layout.width / 2 - 150, y: layout.height * 1.35, width: 300, height: 220 };
  const base: Pose = {
    lens, ring: lens, shape: PHONE_SHAPE, depth: 1, print, border: Math.max(6, print.width * 0.022), turned: 0, studio: 1, opened: 1, shot: SHOTS.above,
    set: boxes.set ?? screen, barrel: boxes.barrel ?? away, range: [lens, lens], caliper: 0, roomLine: 0, bedLine: 0,
    outline: 0, looks: 0, told: 0,
  };
  const at = (mm: number) => ({ lens: mm, ring: mm, range: [mm, mm] as const });
  const read = { looks: LOOKS, told: 1 }; // Stays so to the end: the looking must not run backwards on the way out.
  switch (chapter) {
    case 'wall':
      return { ...base, shape: print.width / print.height, border: 0, studio: 0, opened: 0, shot: SHOTS.behind };
    case 'set': // The set is open. The lens turns to its widest, and only the photo changes.
      return { ...base, ...at(mixRatio(lens, WIDEST, during(t, 0.25, 0.8))), print: fit(print, PHONE_SHAPE), roomLine: during(t, 0.02, 0.2) };
    case 'rooms': { // The room grows, the lens grows with it, and the photo does not change.
      const depth = 2 ** during(t, 0.12, 0.72);
      return { ...base, ...at(WIDEST * depth), print: fit(print, PHONE_SHAPE), depth, shot: shotOf(depth), roomLine: 1, bedLine: during(t, 0, 0.12) };
    }
    case 'pull': { // Room for the pulled photo, whose height stays the same.
      const pulled = fit(print, PHONE_SHAPE * PULLED);
      const width = pulled.height * PHONE_SHAPE * mix(1, PULLED, during(t, 0.25, 0.75));
      return { ...base, ...at(NORMAL_LENS_MM), print: { ...pulled, width }, studio: 0, caliper: 1, outline: during(t, 0.04, 0.2) };
    }
    case 'read': { // A real photo, just as wide, is squeezed into the model's frame and looked at twice. Then the lens turns to the answer.
      const { reading } = layout, found = during(t, 0.56, 0.8), sure = during(t, 0.74, 0.95);
      return { ...base, studio: 0, print: mixBox(fit(print, PHONE_SHAPE * PULLED), fit(print, FRAME_SHAPE), during(t, 0.04, 0.24)), turned: 1,
        lens: NORMAL, ring: mixRatio(WIDEST, reading.lens, found), looks: LOOKS * clamp((t - 0.27) / 0.29), told: clamp((t - 0.62) / 0.33),
        range: [mixRatio(WIDEST, mixRatio(reading.lens, reading.low, sure), found), mixRatio(WIDEST, mixRatio(reading.lens, reading.high, sure), found)] };
    }
    case 'proof': { // The results scroll through. The photo waits above the screen, and the lens shows the picked reading.
      const { lens: mm, low, high } = layout.dial ?? layout.reading;
      return { ...base, ...read, ring: mm, range: [low, high], print: { ...print, y: -print.height * 1.4 }, turned: 1, studio: 0 };
    }
    case 'close': { // The whole room folds toward us until the far wall is wider than the screen. Its dark corners stay outside.
      const shape = screen.width / screen.height, { tanX } = viewFromLens(NORMAL_LENS_MM, shape);
      const near = Math.min(0.62, (0.85 * ROOM.width) / (2 * tanX * ROOM.depth));
      return { ...base, ...read, ...at(NORMAL_LENS_MM), print: screen, shape, border: 0, studio: 0, opened: 0, shot: SHOTS.behind,
        depth: mixRatio(1, near, during(t, 0, 0.7)) };
    }
  }
}

/**
 * The whole page. Even stretches of `time` are chapters that stand still, odd ones the moves between
 * them: 0 to 1 is the first chapter, 1 to 2 the move to the second, and so on.
 */
export function poseAt(time: number, lens: number, layout: Layout): Pose {
  const step = clamp(Math.floor(time / 2), 0, CHAPTERS.length - 1), left = time - step * 2;
  const now = poseOf(CHAPTERS[step], clamp(left), lens, layout);
  if (left <= 1 || step === CHAPTERS.length - 1) return now;
  const next = poseOf(CHAPTERS[step + 1], 0, lens, layout);
  if (CHAPTERS[step] === 'proof') return { ...next, barrel: now.barrel, ring: now.ring, range: now.range, print: risen(next.print, left - 1, layout) };
  const pose = blend(now, next, ease(left - 1));
  if (CHAPTERS[step + 1] === 'read') Object.assign(pose, turnedOver(now, left - 1));
  if (CHAPTERS[step + 1] === 'proof') Object.assign(pose, changedLens(now, next, left - 1, layout));
  // The set must be there before the photo has shrunk enough to show it.
  if (now.studio < next.studio) pose.studio = during(left - 1, 0, 0.25);
  if (now.studio > next.studio) pose.studio = 1 - during(left - 1, 0, 0.5);
  return pose;
}

/** The upper part of the far wall that no furniture hides, as a share of its height. scene/finish.py cuts the checker's wall there. */
const FREE = 0.54;

/** On to the checker: from anywhere in the story we move up to the far wall, until it lies just as the checker shows it (`.wall` in check.css). */
export function toTheWall(now: Pose, moved: number, layout: Layout): Pose {
  const { width, height } = layout, shape = ROOM.width / (ROOM.height * FREE), across = Math.max(width, height * shape), scale = across / ROOM.width;
  // The photo that puts the wall there. It reaches far past the screen.
  const { tanX, tanY } = viewFromLens(NORMAL, PHONE_SHAPE), size = { width: 2 * tanX * ROOM.depth * scale, height: 2 * tanY * ROOM.depth * scale };
  const middle = { x: width - across / 2, y: (height - across / shape) / 2 + (ROOM.height - EYE) * scale };
  const there: Pose = { ...poseOf('close', 1, NORMAL, layout), depth: 1, shape: PHONE_SHAPE, print: { x: middle.x - size.width / 2, y: middle.y - size.height / 2, ...size } };
  // The model's looks belong to the photo that is left behind. If its back shows, it turns to the wall again.
  return { ...blend(now, there, moved), studio: now.studio * (1 - during(moved, 0, 0.5)), turned: now.turned * (1 - during(moved, 0, 0.6)), looks: now.looks, told: now.told, outline: 0 };
}

/** The caliper lets go of the photo, and then it turns over like a card. */
function turnedOver({ outline }: Pose, moved: number): Partial<Pose> {
  return { caliper: 1 - during(moved, 0, 0.36), outline: outline * (1 - during(moved, 0, 0.25)), turned: during(moved, 0.3, 0.9) };
}

/** The results scroll in from below. The lens beside the photo sinks first, and another one comes up with the page. */
function changedLens(now: Pose, next: Pose, moved: number, { height }: Layout): Partial<Pose> {
  const { barrel, ring, range } = moved < 0.25 ? now : next;
  return { ring, range, barrel: moved < 0.25 ? { ...barrel, y: mix(barrel.y, height * 1.1, ease(moved * 4)) } : barrel };
}

/** The last photo comes up right behind the end of the results. Its top edge stays hidden under them, so a fast scroll shows no gap. */
function risen(print: Box, moved: number, { height }: Layout): Box {
  return { ...print, y: Math.max(0, height * (1 - moved) - 120 * clamp(moved * 10)) };
}

/** Scroll position to story time. `tops` holds where each chapter starts, `ends` where it stops standing still. */
export function timeAt(scroll: number, tops: readonly number[], ends: readonly number[]): number {
  for (let i = tops.length - 1; i >= 0; i--) {
    if (scroll < tops[i]) continue;
    if (scroll < ends[i]) return 2 * i + (scroll - tops[i]) / (ends[i] - tops[i]);
    const next = tops[i + 1];
    return next === undefined ? 2 * i + 1 : 2 * i + 1 + clamp((scroll - ends[i]) / Math.max(1, next - ends[i]));
  }
  return 0;
}

/** The way back: the scroll position of a moment in the story. */
export function scrollAt(time: number, tops: readonly number[], ends: readonly number[]): number {
  const i = clamp(Math.floor(time / 2), 0, tops.length - 1), left = time - 2 * i;
  return left < 1 ? mix(tops[i], ends[i], left) : mix(ends[i], tops[i + 1] ?? ends[i], left - 1);
}

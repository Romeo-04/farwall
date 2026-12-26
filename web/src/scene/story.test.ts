import { describe, expect, it } from 'vitest';
import { viewFromLens } from '../lib/geometry.ts';
import { type Box, CHAPTERS, EYE, FRAME_SHAPE, type Layout, LOOKS, PHONE_SHAPE, PULLED, ROOM, fit, modelOf, poseAt, poseOf, scrollAt, timeAt, toTheWall, wallOf } from './story.ts';

const box = (x: number, y: number, width: number, height: number) => ({ x, y, width, height });
const layout: Layout = {
  width: 1400, height: 900, reading: { lens: 24, low: 21, high: 28 },
  chapters: CHAPTERS.map((name) => name === 'wall' ? { print: box(0, 0, 1400, 660), barrel: box(550, 600, 300, 300) }
    : { print: box(80, 380, 480, 360), set: box(620, 80, 720, 700), barrel: box(180, 760, 280, 140) }),
};

describe('the story', () => {
  /** How far into the screen a box reaches from above or below. Not above zero: out of sight. */
  const into = ({ y, height }: Box) => Math.min(y + height, layout.height - y);
  /** How far a box moved. Out of sight it may go anywhere, but it must come back in over an edge. */
  const moved = (before: Box, now: Box) => {
    if (into(before) <= 0 || into(now) <= 0) return Math.max(into(before), into(now), 0);
    return Math.max(...(['x', 'y', 'width', 'height'] as const).map((k) => Math.abs(now[k] - before[k])));
  };

  it('has no jumps: a small scroll never moves anything far', () => {
    let before = poseAt(0, 26, layout);
    for (let time = 0.01; time < 2 * CHAPTERS.length - 1; time += 0.01) {
      const now = poseAt(time, 26, layout);
      expect(moved(before.print, now.print), `photo at ${time.toFixed(2)}`).toBeLessThan(75);
      expect(Math.abs(Math.log(now.lens / before.lens)), `lens at ${time.toFixed(2)}`).toBeLessThan(0.08);
      expect(Math.abs(Math.log(now.depth / before.depth)), `depth at ${time.toFixed(2)}`).toBeLessThan(0.1);
      before = now;
    }
  });

  it('keeps the photo the same while the room doubles in depth', () => {
    const spots = [[-1.45, 0.4, 3.4], [0.8, -0.8, 1.31], [1.45, 1.15, 0.9]] as const; // across, up from the eye, away
    const photo = (t: number) => {
      const pose = poseOf('rooms', t, 26, layout), view = viewFromLens(pose.lens, PHONE_SHAPE);
      return spots.flatMap(([x, y, z]) => [x / (z * pose.depth) / view.tanX, y / (z * pose.depth) / view.tanY]);
    };
    expect(poseOf('rooms', 1, 26, layout).depth).toBeCloseTo(2);
    for (const t of [0.3, 0.5, 1]) photo(t).forEach((value, i) => expect(value).toBeCloseTo(photo(0)[i], 9));
  });

  it('shows the same two rooms in the small model', () => {
    const screen = { width: 500, height: 320 }, end = poseOf('rooms', 1, 26, layout);
    expect(modelOf(2, 26, screen)).toMatchObject({ lens: 26, depth: 2, shot: end.shot, set: box(0, 0, 500, 320), roomLine: 1 });
    expect(modelOf(1, 13, screen).shot).toEqual(poseOf('rooms', 0, 26, layout).shot);
  });

  it('pulls the photo 20% wider and leaves its height alone', () => {
    const start = poseOf('pull', 0, 26, layout).print, end = poseOf('pull', 1, 26, layout).print;
    expect(start.width / start.height).toBeCloseTo(PHONE_SHAPE);
    expect(end.width / start.width).toBeCloseTo(1.2);
    expect(end.height).toBeCloseTo(start.height);
    expect(end.width).toBeLessThanOrEqual(480);
  });

  it('squeezes the pulled photo into the frame, then turns the ring to the reading', () => {
    const start = poseOf('read', 0, 26, layout), end = poseOf('read', 1, 26, layout);
    expect(start.print.width / start.print.height).toBeCloseTo(PHONE_SHAPE * PULLED);
    expect(start.range[1] / start.range[0]).toBeCloseTo(1);
    expect(end.print.width / end.print.height).toBeCloseTo(FRAME_SHAPE);
    expect([end.ring, ...end.range].map((mm) => Math.round(mm))).toEqual([24, 21, 28]);
    expect([start.lens, end.lens]).toEqual([26, 26]); // Reading a photo does not change it.
    expect(end.shape).toBe(PHONE_SHAPE); // Only the paper changes shape. What the lens saw stays the same.
  });

  it('turns the photo over once the caliper has let go, and shows its back until it has left the screen', () => {
    const stands = 2 * CHAPTERS.indexOf('read');
    expect(poseAt(stands - 1, 26, layout)).toMatchObject({ caliper: 1, outline: 1, turned: 0 });
    for (let time = stands - 1; time < stands; time += 0.01) {
      const { caliper, outline, turned } = poseAt(time, 26, layout);
      if (turned > 0.02) expect([caliper, outline], `at ${time.toFixed(2)}`).toEqual([0, 0]);
    }
    for (let time = stands; into(poseAt(time, 26, layout).print) > 0; time += 0.05) expect(poseAt(time, 26, layout).turned).toBe(1);
    expect(poseOf('close', 0, 26, layout).turned).toBe(0); // The page ends in the room where it began.
  });

  it('never starts to look again once the photo has been read', () => {
    const read = 2 * CHAPTERS.indexOf('read') + 1;
    for (let time = read; time < 2 * CHAPTERS.length; time += 0.1) expect(poseAt(time, 26, layout)).toMatchObject({ looks: LOOKS, told: 1 });
  });

  it('knows where the far wall is on the screen', () => {
    const pose = poseOf('wall', 0, 26, layout), wall = wallOf(pose), wide = wallOf({ ...pose, lens: 13 });
    expect(wall.width / wall.height).toBeCloseTo(ROOM.width / ROOM.height);
    expect(wide.width / wall.width).toBeCloseTo(0.5);
    // Eye height stays on the middle line of the photo, whatever the lens.
    for (const seen of [wall, wide]) expect(seen.y + seen.height * (1 - EYE / ROOM.height)).toBeCloseTo(330);
    // A room half as deep looks twice as near.
    expect(wallOf({ ...pose, depth: 0.5 }).width / wall.width).toBeCloseTo(2);
  });

  it('goes to the far wall from every chapter, and stops where the checker shows it', () => {
    for (const screen of [{ width: 1400, height: 900 }, { width: 390, height: 844 }, { width: 2400, height: 800 }]) {
      const page = { ...layout, ...screen }, shape = 1600 / 745; // The checker's picture of the wall.
      const across = Math.max(screen.width, screen.height * shape); // `cover`, and `100% 50%`.
      for (const chapter of CHAPTERS) {
        const now = poseOf(chapter, 0.5, 26, page), there = toTheWall(now, 1, page), { x, y, width, height } = wallOf(there);
        expect(toTheWall(now, 0, page)).toEqual({ ...now, outline: 0 });
        expect(there.turned).toBe(0); // The wall is on the front.
        expect(width / across).toBeCloseTo(1, 2);
        expect(x + width).toBeCloseTo(screen.width);
        expect(y).toBeCloseTo((screen.height - across / shape) / 2, 0);
        expect(height / width).toBeCloseTo(ROOM.height / ROOM.width);
      }
    }
  });

  it('brings the last photo up right behind the results, without a gap', () => {
    const out = 2 * CHAPTERS.indexOf('proof') + 1;
    for (let part = 0; part <= 1; part += 0.05) {
      const { print, shape, border } = poseAt(out + part, 26, layout), end = layout.height * (1 - part); // Where the results end on the screen.
      if (part > 0) expect(print.y).toBeLessThanOrEqual(end);
      if (part > 0) expect(end - print.y).toBeLessThan(121);
      if (part > 0) expect([shape, border]).toEqual([1400 / 900, 0]);
    }
    expect(poseAt(out + 1, 26, layout).print).toEqual(box(0, 0, 1400, 900));
  });

  it('shows the picked test photo on the lens of the results', () => {
    const picked = { ...layout, dial: { lens: 15, low: 13, high: 18 } }, proof = 2 * CHAPTERS.indexOf('proof');
    expect(poseAt(proof + 0.5, 26, picked)).toMatchObject({ ring: 15, range: [13, 18] });
    expect(poseAt(proof - 0.9, 26, picked).ring).toBeCloseTo(24); // The lens beside the photo keeps its answer while it sinks.
    expect(poseAt(proof - 0.76, 26, picked).barrel.y).toBeGreaterThan(900);
  });

  it('lets the visitor hold the lens in the first chapter only', () => {
    expect(poseAt(0, 17, layout).lens).toBe(17);
    expect(poseOf('rooms', 0, 17, layout).lens).toBe(13);
  });
});

describe('scroll to story time', () => {
  const tops = [0, 1000, 3000], ends = [100, 2000, 3500];
  it.each([[0, 0], [50, 0.5], [100, 1], [550, 1.5], [1000, 2], [1500, 2.5], [2500, 3.5], [3500, 5], [9000, 5], [-40, 0]])(
    '%d px is %d', (scroll, time) => expect(timeAt(scroll, tops, ends)).toBeCloseTo(time));

  it('finds the way back to every moment, also in a window of another shape', () => {
    for (let time = 0; time <= 5; time += 0.125) {
      expect(timeAt(scrollAt(time, tops, ends), tops, ends)).toBeCloseTo(time);
      expect(timeAt(scrollAt(time, [0, 400, 1100], [150, 800, 1300]), [0, 400, 1100], [150, 800, 1300])).toBeCloseTo(time);
    }
  });
});

it('fits a shape into a box without leaving it', () => {
  expect(fit(box(10, 10, 100, 100), 2)).toEqual(box(10, 35, 100, 50));
  expect(fit(box(10, 10, 100, 50), 1)).toEqual(box(35, 10, 50, 50));
});

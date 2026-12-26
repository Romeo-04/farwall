import { describe, expect, test } from 'vitest';
import { Pace } from './pace.ts';

/** Draws on a machine that needs `cost` milliseconds for a frame of this density, and gives the density it ends with. */
function draw(pace: Pace, cost: (density: number) => number, frames = 600) {
  for (let i = 0; i < frames; i++) pace.next(cost(pace.density));
  return pace.density;
}

describe('Pace', () => {
  test('leaves a fast machine alone', () => {
    expect(draw(new Pace(2), () => 16.7)).toBe(2);
  });

  test('draws fewer pixels until the frames come in time', () => {
    const cost = (density: number) => Math.max(16.7, 12 * density ** 2), density = draw(new Pace(2), cost);
    expect(density).toBeLessThan(2);
    expect(cost(density)).toBeLessThan(25);
  });

  test('never goes below one dot of the picture for each dot of the page', () => {
    expect(draw(new Pace(2), (density) => 90 * density ** 2)).toBe(1);
    expect(draw(new Pace(1), () => 90)).toBe(1);
  });

  test('goes back when fewer pixels do not help, and leaves it there', () => {
    for (const density of [2, 1.25]) {
      const pace = new Pace(density), saving = () => 33.3; // A browser that saves energy holds itself to 30 frames.
      expect(draw(pace, saving, 45)).toBeLessThan(density);
      expect(draw(pace, saving)).toBe(density);
      expect(draw(pace, saving)).toBe(density);
    }
  });

  test('cuts again when a later part of the page is heavier', () => {
    const pace = new Pace(2), first = draw(pace, (density) => 9 * density ** 2), later = draw(pace, (density) => 16 * density ** 2);
    expect(later).toBeLessThan(first);
  });

  test('is not fooled by a few late frames', () => {
    let i = 0;
    expect(draw(new Pace(2), () => i++ % 5 ? 16.7 : 120)).toBe(2);
  });

  test('says when to draw at another density', () => {
    const pace = new Pace(2), told: boolean[] = [];
    for (let i = 0; i < 40; i++) told.push(pace.next(60));
    expect(told.filter(Boolean)).toHaveLength(1);
    expect(told[39]).toBe(true);
  });
});

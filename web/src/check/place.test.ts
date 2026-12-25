import { describe, expect, it } from 'vitest';
import { REACH } from '../scene/caliper.ts';
import { hangIn, ruleFor } from './place.ts';

const area = { x: 40, y: 100, width: 600, height: 500 };

describe('hanging a photo', () => {
  it.each([[4 / 3, 600, 450], [3 / 4, 375, 500], [4, 600, 150]])('fits shape %f into its area', (shape, width, height) => {
    const box = hangIn(area, shape);
    expect(box.width).toBeCloseTo(width);
    expect(box.height).toBeCloseTo(height);
    expect(box.x + box.width / 2).toBeCloseTo(340);
    expect(box.y + box.height / 2).toBeCloseTo(350);
  });

  it.each([[1.6, 1.33], [1.2, 1.5]])('moves only the right edge when a stretch is undone: file %f, taken at %f', (file, taken) => {
    const widest = Math.max(file, taken), sent = hangIn(area, file, widest), undone = hangIn(area, taken, widest);
    expect([undone.x, undone.y, undone.height]).toEqual([sent.x, sent.y, sent.height]);
    expect(sent.width / undone.width).toBeCloseTo(file / taken);
    expect(Math.max(sent.x + sent.width, undone.x + undone.width)).toBeLessThanOrEqual(area.x + area.width + 1e-9);
  });
});

describe('the scale on the caliper', () => {
  it('has 1.0 where the right edge was when the photo was taken', () => {
    expect(ruleFor(480, 1.2)).toEqual({ trueWidth: 400, from: 0.9, to: 1.3, end: 584 });
  });
  it.each([0.7, 0.83, 0.97, 1, 1.04, 1.33, 1.8])('shows both 1.0 and %f, with room on either side', (stretch) => {
    const { from, to } = ruleFor(400, stretch);
    expect(from).toBeLessThanOrEqual(Math.min(1, stretch) - 0.099);
    expect(to).toBeGreaterThanOrEqual(Math.max(1, stretch) + 0.099);
  });
  it.each([[1.2, 400], [0.94, 400], [0.77, 520]])('sticks out of the slider at %f, for a photo that can become %i wide', (stretch, widest) => {
    const { end } = ruleFor(400, stretch, widest);
    expect(end - widest).toBeGreaterThan(REACH.right);
    expect(end - widest).toBeLessThan(REACH.right + 20); // The page keeps no more room than this free.
  });
});

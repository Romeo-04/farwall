import { describe, expect, it } from 'vitest';
import shared from '../../../contract/look-cases.json';
import { combine, copySize, naturalParts, pixelsOf } from './look.ts';

describe('two looks at one photo, as in training', () => {
  for (const c of shared.cases) {
    const parts = naturalParts(c.guess);
    it(`cuts the same parts from ${c.width} x ${c.height}`, () => {
      expect(parts.map((part) => pixelsOf(part, c.width, c.height)).map((p) => [p.x, p.y, p.width, p.height])).toEqual(c.pixels);
    });
    it(`makes the same reading for ${c.width} x ${c.height}`, () => {
      const { lens, lensSpread, trueShape, shapeSpread, room } = combine(c.first, c.second, parts);
      expect(lens).toBeCloseTo(c.reading.lens_mm, 6);
      expect(lensSpread).toBeCloseTo(c.reading.lens_spread, 8);
      expect(trueShape).toBeCloseTo(c.reading.true_shape, 8);
      expect(shapeSpread).toBeCloseTo(c.reading.shape_spread, 8);
      expect(room).toBeCloseTo(c.reading.room, 8);
    });
  }

  it('brings large photos down to the same sizes', () => {
    for (const { size, copy } of shared.copies) expect(copySize(size[0], size[1])).toEqual(copy);
  });
});

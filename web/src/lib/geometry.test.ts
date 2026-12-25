import { describe, expect, it } from 'vitest';
import cases from '../../../contract/geometry-cases.json';
import { acrossDeg, depthFactor, diagonalDeg, lensMm, stretchOf, trueShape, updownDeg, viewFromLens } from './geometry.ts';

describe('lens and view', () => {
  for (const c of cases.lens_to_view) {
    it(`${c.lens_mm} mm on a ${c.shape.toFixed(2)} photo shows ${c.across_deg}° across`, () => {
      const view = viewFromLens(c.lens_mm, c.shape);
      expect(acrossDeg(view)).toBeCloseTo(c.across_deg, 0.9);
      expect(updownDeg(view)).toBeCloseTo(c.updown_deg, 0.9);
      expect(diagonalDeg(view)).toBeCloseTo(c.diagonal_deg, 0.9);
      expect(lensMm(view)).toBeCloseTo(c.lens_mm, 6);
      expect(trueShape(view)).toBeCloseTo(c.shape, 6);
    });
  }
  for (const c of cases.stretch) it(c.about, () => expect(stretchOf(c.file_shape, c.true_shape)).toBeCloseTo(c.stretch, 4));
  for (const c of cases.depth_factor) it(c.about, () => expect(depthFactor(c.lens_mm)).toBeCloseTo(c.factor, 4));
});

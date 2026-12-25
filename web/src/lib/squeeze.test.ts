import { describe, expect, it } from 'vitest';
import shared from '../../../contract/squeeze-cases.json';
import { squeeze } from './squeeze.ts';

describe('squeezing a photo into the frame, as OpenCV does it in training', () => {
  for (const c of shared.cases) {
    it(c.name, () => {
      const pixels = Uint8ClampedArray.from(atob(c.rgba), (ch) => ch.charCodeAt(0));
      const out = squeeze(rows(pixels, c.width), c.width, c.height, shared.frame[0], shared.frame[1]);
      const wanted = Uint8Array.from(atob(c.rgb_squeezed), (ch) => ch.charCodeAt(0));
      let worst = 0;
      for (let i = 0; i < wanted.length; i++) worst = Math.max(worst, Math.abs(out[i] * 255 - wanted[i]));
      expect(out.length).toBe(wanted.length);
      expect(worst).toBeLessThanOrEqual(shared.tolerance);
    });
  }
});

/** Hand over the photo a few rows at a time, as the page does for very large photos. */
function rows(pixels: Uint8ClampedArray, width: number) {
  return (from: number, count: number) => pixels.subarray(from * width * 4, (from + count) * width * 4);
}

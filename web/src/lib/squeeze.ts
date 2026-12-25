/**
 * Fit a whole photo into the model's frame and forget its own shape. The Python twin is `squeeze` in
 * ml/farwall/geometry.py, and both must pass contract/squeeze-cases.json: a different way of making a
 * photo small would hand the model a picture it was not trained on.
 *
 * The photo arrives a few rows at a time, so a 100-megapixel file never sits in memory twice.
 */

/** RGBA bytes for `count` rows, starting at row `from`. */
export type Rows = (from: number, count: number) => Uint8ClampedArray;

export const ROWS_AT_ONCE = 256;

/** Returns red, green, blue for each spot of the frame, row by row, from 0 to 1. */
export function squeeze(rows: Rows, width: number, height: number, toWidth: number, toHeight: number): Float32Array {
  const shrinking = width >= toWidth && height >= toHeight;
  const plan = shrinking ? shares : blend;
  const across = plan(width, toWidth), down = plan(height, toHeight);
  const out = new Float32Array(toWidth * toHeight * 3);
  let next = 0; // The first target row that may still need this strip.
  for (let from = 0; from < height; from += ROWS_AT_ONCE) {
    const count = Math.min(ROWS_AT_ONCE, height - from);
    const strip = narrow(rows(from, count), width, count, across, toWidth);
    while (next < toHeight && down.start[next] + down.weights[next].length <= from) next++;
    for (let y = next; y < toHeight && down.start[y] < from + count; y++) {
      down.weights[y].forEach((weight, i) => {
        const row = down.start[y] + i - from;
        if (row < 0 || row >= count) return;
        for (let x = 0; x < toWidth * 3; x++) out[y * toWidth * 3 + x] += weight * strip[row * toWidth * 3 + x];
      });
    }
  }
  for (let i = 0; i < out.length; i++) out[i] = Math.min(255, Math.round(out[i])) / 255; // Whole steps, like OpenCV.
  return out;
}

/** Which source spots feed each target spot, and how much each one counts. */
interface Plan { start: Int32Array; weights: number[][] }

/** Smaller: every source spot counts for the part of it that falls inside the target spot. */
function shares(from: number, to: number): Plan {
  const step = from / to;
  return plan(to, (i) => {
    const low = i * step, high = Math.min(from, low + step);
    const first = Math.floor(low + 1e-9), last = Math.min(from, Math.ceil(high - 1e-9));
    const weights = [];
    for (let s = first; s < last; s++) weights.push((Math.min(s + 1, high) - Math.max(s, low)) / (high - low));
    return [first, weights];
  });
}

/** Larger: a straight blend between the two nearest source spots. */
function blend(from: number, to: number): Plan {
  return plan(to, (i) => {
    const place = Math.min(from - 1, Math.max(0, ((i + 0.5) * from) / to - 0.5));
    const first = Math.min(from - 1, Math.floor(place)), part = place - first;
    return [first, part > 0 && first + 1 < from ? [1 - part, part] : [1]];
  });
}

function plan(to: number, at: (i: number) => [number, number[]]): Plan {
  const start = new Int32Array(to), weights: number[][] = [];
  for (let i = 0; i < to; i++) [start[i], weights[i]] = at(i);
  return { start, weights };
}

function narrow(rgba: Uint8ClampedArray, width: number, count: number, across: Plan, toWidth: number): Float32Array {
  const out = new Float32Array(count * toWidth * 3);
  for (let y = 0; y < count; y++) {
    for (let x = 0; x < toWidth; x++) {
      const weights = across.weights[x], to = (y * toWidth + x) * 3;
      let from = (y * width + across.start[x]) * 4, red = 0, green = 0, blue = 0;
      for (let i = 0; i < weights.length; i++, from += 4) {
        red += weights[i] * rgba[from];
        green += weights[i] * rgba[from + 1];
        blue += weights[i] * rgba[from + 2];
      }
      out[to] = red;
      out[to + 1] = green;
      out[to + 2] = blue;
    }
  }
  return out;
}

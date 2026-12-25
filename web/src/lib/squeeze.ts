/**
 * Fit a whole photo into the model's frame and forget its own shape. The Python twin is `squeeze` in
 * ml/farwall/geometry.py, and both must pass contract/squeeze-cases.json.
 *
 * It gives the very bytes that OpenCV gives in training, so every sum here is rounded where OpenCV rounds it. One step
 * of difference in a few spots is enough to move the next cut by a pixel, and the model's answer by a percent.
 *
 * The photo arrives a few rows at a time, so a 100-megapixel file never sits in memory twice.
 */

/** RGBA bytes for `count` rows, starting at row `from`. */
export type Rows = (from: number, count: number) => Uint8ClampedArray;

export const ROWS_AT_ONCE = 256;

const { fround } = Math;
/** The steps in which OpenCV holds a share when it makes a photo larger. */
const STEPS = 2048;

/** Returns red, green, blue for each spot of the frame, row by row, from 0 to 1. */
export function squeeze(rows: Rows, width: number, height: number, toWidth: number, toHeight: number): Float32Array {
  const shrinking = width >= toWidth && height >= toHeight;
  const plan = shrinking ? shares : blend;
  const across = plan(width, toWidth), down = plan(height, toHeight);
  const part: (weight: number, value: number) => number = shrinking ? (weight, value) => fround(weight * value) : (weight, value) => (weight * (value >> 4)) >> 16;
  const finish: (value: number) => number = !shrinking ? (value) => (value + 2) >> 2 : width === 2 * toWidth && height === 2 * toHeight ? Math.round : toEven;
  const out = new Float32Array(toWidth * toHeight * 3);
  let next = 0; // The first target row that may still need this strip.
  for (let from = 0; from < height; from += ROWS_AT_ONCE) {
    const count = Math.min(ROWS_AT_ONCE, height - from);
    const strip = narrow(rows(from, count), width, count, across, toWidth);
    while (next < toHeight && down[next].spots.at(-1)! < from) next++;
    for (let y = next; y < toHeight && down[y].spots[0] < from + count; y++) {
      down[y].weights.forEach((weight, i) => {
        const row = down[y].spots[i] - from;
        if (row < 0 || row >= count) return;
        for (let x = 0; x < toWidth * 3; x++) out[y * toWidth * 3 + x] += part(weight, strip[row * toWidth * 3 + x]);
      });
    }
  }
  for (let i = 0; i < out.length; i++) out[i] = Math.min(255, finish(out[i])) / 255;
  return out;
}

/** An exact half goes to the even neighbour. OpenCV rounds so too, except where four spots become one. */
function toEven(value: number): number {
  const near = Math.round(value);
  return near - value === 0.5 && near % 2 === 1 ? near - 1 : near;
}

/** The source spots that feed each target spot, and how much each one counts. */
type Plan = { spots: number[]; weights: number[] }[];

/** Smaller: every source spot counts for the part of it that falls inside the target spot. */
function shares(from: number, to: number): Plan {
  const step = 1 / (to / from);
  return Array.from({ length: to }, (_, i) => {
    const low = i * step, high = Math.min(from, low + step);
    const first = Math.floor(low + 1e-9), last = Math.min(from, Math.ceil(high - 1e-9));
    const spots = Array.from({ length: last - first }, (_, s) => first + s);
    return { spots, weights: spots.map((s) => fround((Math.min(s + 1, high) - Math.max(s, low)) / (high - low))) };
  });
}

/** Larger: a straight blend between the two nearest source spots, in whole steps. At the edges both are the same spot. */
function blend(from: number, to: number): Plan {
  const step = 1 / (to / from);
  return Array.from({ length: to }, (_, i) => {
    const place = fround((i + 0.5) * step - 0.5), first = Math.floor(place), share = fround(place - first);
    return { spots: [Math.max(0, first), Math.min(from - 1, first + 1)], weights: [toEven(fround(1 - share) * STEPS), toEven(share * STEPS)] };
  });
}

function narrow(rgba: Uint8ClampedArray, width: number, count: number, across: Plan, toWidth: number): Float32Array {
  const out = new Float32Array(count * toWidth * 3);
  for (let y = 0; y < count; y++) {
    for (let x = 0; x < toWidth; x++) {
      const { spots, weights } = across[x], to = (y * toWidth + x) * 3;
      let red = 0, green = 0, blue = 0;
      for (let i = 0; i < weights.length; i++) {
        const from = (y * width + spots[i]) * 4;
        red = fround(red + fround(weights[i] * rgba[from]));
        green = fround(green + fround(weights[i] * rgba[from + 1]));
        blue = fround(blue + fround(weights[i] * rgba[from + 2]));
      }
      out[to] = red;
      out[to + 1] = green;
      out[to + 2] = blue;
    }
  }
  return out;
}

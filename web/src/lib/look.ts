/**
 * Two looks at one photo. The first look at the whole says roughly how far the squeezed photo is from
 * its true shape. The second uses that to cut parts which should look natural, and the answers are averaged.
 * The shape of the file is used in neither. The Python twin is ml/farwall/reading.py, and both must pass
 * contract/look-cases.json.
 */
import { FRAME, lensMm, viewFromLens } from './geometry.ts';

const NATURAL = FRAME.width / FRAME.height;
/** Size, then place across and up-down: 0 is the left or upper edge, 1 the right or lower one. */
export const PLACES = [
  [1, 0.5, 0.5], [0.62, 0, 0.7], [0.62, 1, 0.7], [0.62, 0.5, 0.6], [0.62, 0.5, 1], [0.62, 0.25, 0.3], [0.62, 0.75, 0.3],
] as const;
/** The model's numbers for one picture, in this order. */
const LENS = 0, SHAPE = 1, ROOM = 4, LENS_SPREAD = 5, SHAPE_SPREAD = 6;
export const NUMBERS = 7;
/** The model says lenses as a distance from this one, on a log scale. */
const LENS_CENTRE = Math.log(24);

/** A box inside a photo, as shares of its width and height. */
export interface Part { x: number; y: number; width: number; height: number }

/** What the model makes of one photo. The spreads are on a log scale. */
export interface Answer { lens: number; lensSpread: number; trueShape: number; shapeSpread: number; room: number }

type Row = ArrayLike<number>;

/** Parts with the frame's own shape, provided that the photo's true shape is `trueShape`. */
export function naturalParts(trueShape: number): Part[] {
  const width = Math.min(1, NATURAL / trueShape), height = Math.min(1, trueShape / NATURAL);
  return PLACES.map(([size, x, y]) => ({ x: (1 - width * size) * x, y: (1 - height * size) * y, width: width * size, height: height * size }));
}

/** The part of a photo of this size in whole pixels. */
export function pixelsOf(part: Part, width: number, height: number): Part {
  const w = Math.max(1, Math.round(width * part.width)), h = Math.max(1, Math.round(height * part.height));
  return { x: Math.min(Math.round(width * part.x), width - w), y: Math.min(Math.round(height * part.y), height - h), width: w, height: h };
}

/** Surer answers count for more. The spread stays that of a typical answer. */
function average(values: number[], spreads: number[]): [number, number] {
  let sum = 0, weights = 0;
  values.forEach((value, i) => { sum += value / spreads[i]; weights += 1 / spreads[i]; });
  return [sum / weights, values.length / weights];
}

/** The true shape after the first look: the whole photo and its mirror image. */
export function guessOf(first: Row[]): number {
  return Math.exp(average(first.map((row) => row[SHAPE]), first.map((row) => row[SHAPE_SPREAD]))[0]);
}

export function combine(first: Row[], second: Row[], parts: Part[]): Answer {
  const shapes = [...first.map((row) => row[SHAPE]), ...second.map((row, i) => row[SHAPE] + Math.log(parts[i].height / parts[i].width))];
  const lenses = first.map((row) => row[LENS] + LENS_CENTRE), lensSpreads = first.map((row) => row[LENS_SPREAD]);
  PLACES.forEach(([, x, y], i) => {
    if (x !== 0.5 || y !== 0.5) return; // Away from the middle a part has no lens of its own.
    const seen = viewFromLens(Math.exp(second[i][LENS] + LENS_CENTRE), Math.exp(second[i][SHAPE]));
    lenses.push(Math.log(lensMm({ tanX: seen.tanX / parts[i].width, tanY: seen.tanY / parts[i].height })));
    lensSpreads.push(second[i][LENS_SPREAD]);
  });
  const [lens, lensSpread] = average(lenses, lensSpreads);
  const [shape, shapeSpread] = average(shapes, [...first, ...second].map((row) => row[SHAPE_SPREAD]));
  const room = first.reduce((sum, row) => sum + row[ROOM], 0) / first.length;
  return { lens: Math.exp(lens), lensSpread, trueShape: Math.exp(shape), shapeSpread, room: 1 / (1 + Math.exp(-room)) };
}

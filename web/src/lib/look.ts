/**
 * Two looks at one photo. The first look at the whole says roughly how far the squeezed photo is from
 * its true shape. The second uses that to cut parts which should look natural, and the answers are averaged.
 * The shape of the file is used in neither. The Python twin is ml/farwall/reading.py, and both must pass
 * contract/look-cases.json.
 */
import { FRAME, lensMm, viewFromLens } from './geometry.ts';
import { type Rows, squeeze } from './squeeze.ts';

const NATURAL = FRAME.width / FRAME.height;
/** Size, then place across and up-down: 0 is the left or upper edge, 1 the right or lower one. */
export const PLACES = [
  [1, 0.5, 0.5], [0.62, 0, 0.7], [0.62, 1, 0.7], [0.62, 0.5, 0.6], [0.62, 0.5, 1], [0.62, 0.25, 0.3], [0.62, 0.75, 0.3],
] as const;
/** A photo with a longer side than this is made smaller once, before any look. The rest would only cost time. */
const LARGEST = 1024;
/** Where the model's numbers for one picture stand. */
export const COLUMNS = { lens: 0, shape: 1, room: 4, lens_spread: 5, shape_spread: 6 };
const { lens: LENS, shape: SHAPE, room: ROOM, lens_spread: LENS_SPREAD, shape_spread: SHAPE_SPREAD } = COLUMNS;
/** The model says lenses as a distance from this one, on a log scale. */
export const LENS_CENTRE_MM = 24;
const LENS_CENTRE = Math.log(LENS_CENTRE_MM);

/** A box inside a photo, as shares of its width and height. */
export interface Part { x: number; y: number; width: number; height: number }

/** What the model makes of one photo. The spreads are on a log scale. */
export interface Answer { lens: number; lensSpread: number; trueShape: number; shapeSpread: number; room: number }

type Row = ArrayLike<number>;
/** The model: one squeezed picture in, its row of numbers out. */
export type Ask = (picture: Float32Array) => Promise<Row>;
/** Pixels as red, green, blue and opacity, row by row. `ImageData` is one. */
export interface Picture { width: number; height: number; data: Uint8ClampedArray }

export const WHOLE: Part = { x: 0, y: 0, width: 1, height: 1 };

/** Parts with the frame's own shape, provided that the photo's true shape is `trueShape`. */
export function naturalParts(trueShape: number): Part[] {
  const width = Math.min(1, NATURAL / trueShape), height = Math.min(1, trueShape / NATURAL);
  return PLACES.map(([size, x, y]) => ({ x: (1 - width * size) * x, y: (1 - height * size) * y, width: width * size, height: height * size }));
}

/** The size of the copy that both looks use. */
export function copySize(width: number, height: number): [number, number] {
  const share = Math.min(1, LARGEST / Math.max(width, height));
  return [Math.max(1, Math.round(width * share)), Math.max(1, Math.round(height * share))];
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

/** Both looks at a copy no larger than `copySize` says. `looking` hears which part is next. */
export async function lookTwice(copy: Picture, ask: Ask, looking: (part: Part) => void = () => {}): Promise<Answer> {
  looking(WHOLE);
  const whole = cut(copy, WHOLE), first = [await ask(whole), await ask(mirrored(whole))];
  const parts = naturalParts(guessOf(first)), second: Row[] = [];
  for (const part of parts) {
    looking(part);
    second.push(await ask(cut(copy, part)));
  }
  return combine(first, second, parts);
}

/** The part, squeezed into the model's frame. */
function cut({ width, height, data }: Picture, part: Part): Float32Array {
  const box = pixelsOf(part, width, height), bytes = box.width * 4;
  const rows: Rows = (from, count) => {
    const out = new Uint8ClampedArray(count * bytes);
    for (let y = 0; y < count; y++) {
      const start = ((box.y + from + y) * width + box.x) * 4;
      out.set(data.subarray(start, start + bytes), y * bytes);
    }
    return out;
  };
  return squeeze(rows, box.width, box.height, FRAME.width, FRAME.height);
}

function mirrored(picture: Float32Array): Float32Array {
  const out = new Float32Array(picture.length), wide = FRAME.width;
  for (let y = 0; y < FRAME.height; y++) {
    for (let x = 0; x < wide; x++) {
      const to = (y * wide + x) * 3, from = (y * wide + wide - 1 - x) * 3;
      for (let c = 0; c < 3; c++) out[to + c] = picture[from + c];
    }
  }
  return out;
}

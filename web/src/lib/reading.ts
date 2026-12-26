/** What an answer means: each number with its range, and plain words for both. */
import model from '../../../contract/model.json';
import { called_narrower, called_wider, in_range } from '../../../ml/results/page.json';
import { depthFactor } from './geometry.ts';
import type { LensNote } from './lens-note.ts';
import type { Answer } from './look.ts';
import { type Fault, MOST_PIXELS, SMALLEST_SIDE } from './photo.ts';
import { depthWords } from './words.ts';

/** A headline and the line below it. */
export interface Words { title: string; way: string }
/** The range is set to hold the true value for 8 photos in 10. */
export interface Ranged { value: number; low: number; high: number }
export type Verdict = 'wider' | 'narrower' | 'natural';
/** Why the numbers mean little: the model has only learned single photos of rooms. */
export type Doubt = 'no room' | 'too long';

export interface Reading {
  /** In mm, as on a 35 mm camera. */
  lens: Ranged;
  /** Width divided by height when the photo was taken. */
  trueShape: Ranged;
  fileShape: number;
  /** File shape divided by true shape. */
  stretch: Ranged;
  /** What this photo could measure with nothing done to it. Outside of it the verdict is wider or narrower. */
  untouched: { low: number; high: number };
  verdict: Verdict;
  doubt: Doubt | null;
}

/** Longer than this, or as tall, and it is hardly ever one photo. */
const PANORAMA = 2.4;

/**
 * An unsure model stays close to the usual shape. Beside a file that would look like a stretch, so the lean
 * measured on untouched photos is taken out first. The Python twin is `settle` in ml/farwall/reading.py.
 */
const straighten = (shape: number) => Math.exp((Math.log(shape) - model.lean.shift) / model.lean.slope);

export function readingOf(answer: Answer, fileShape: number): Reading {
  const range = (value: number, spread: number): Ranged => ({ value, low: value * Math.exp(-spread), high: value * Math.exp(spread) });
  const trueShape = range(straighten(answer.trueShape), answer.shapeSpread * model.range.shape);
  const stretch = { value: fileShape / trueShape.value, low: fileShape / trueShape.high, high: fileShape / trueShape.low };
  const untouched = { low: Math.exp(answer.shapeSpread * model.verdict.narrower), high: Math.exp(answer.shapeSpread * model.verdict.wider) };
  return {
    lens: range(answer.lens, answer.lensSpread * model.range.lens), trueShape, fileShape, stretch, untouched,
    verdict: stretch.value > untouched.high ? 'wider' : stretch.value < untouched.low ? 'narrower' : 'natural',
    doubt: answer.room < model.room_at_least ? 'no room' : Math.max(fileShape, 1 / fileShape) > PANORAMA ? 'too long' : null,
  };
}

/** Every sentence about the lens uses the whole number on the screen, so a reader who checks the sum gets the same answer. */
const shown = (mm: number) => Math.round(mm);
/** Keeps these words on one line. */
const together = (words: string) => words.replaceAll(' ', '\u00a0');

const DOUBTS: Record<Doubt, Words> = {
  'no room': { title: 'This does not look like a room.', way: 'Farwall has only learned the inside of rooms. For this picture its numbers may be far off.' },
  'too long': { title: 'This looks like a panorama.', way: 'A picture this long is usually made of several photos. Then there is no single lens to read, and the numbers mean little.' },
};

/** What the lens does to the room, or why this picture cannot tell. */
export function opening(reading: Reading): Words {
  if (reading.doubt) return DOUBTS[reading.doubt];
  return { title: `This room ${depthWords(shown(reading.lens.value), 'about ')}.`, way: lensLine(reading) };
}

export function lensLine({ lens: { value, low, high } }: Reading): string {
  const mm = shown(value), beside = mm < 15 ? "as wide as a phone's 0.5x camera" : mm < 22.5 ? "wider than a phone's main camera"
    : mm < 30 ? "like a phone's main camera" : "longer than a phone's main camera";
  const range = shown(low) === shown(high) ? '' : ` Most likely between ${together(`${shown(low)} and ${shown(high)} mm`)}.`;
  return `The lens was about ${together(`${mm} mm`)}, ${beside}.${range}`;
}

/** 1.18 becomes "18% wider". */
export function widerWords(stretch: number): string {
  const share = Math.round((stretch - 1) * 100);
  return share === 0 ? 'as wide as it was' : `${Math.abs(share)}% ${share > 0 ? 'wider' : 'narrower'}`;
}

export function stretchWords({ verdict, stretch }: Reading): string {
  if (verdict === 'natural') return 'No clear sign of stretching.';
  return `It looks about ${widerWords(stretch.value)} than when it was taken.`;
}

/** How much the sentence above is worth. */
export function stretchHint({ verdict, stretch, untouched }: Reading): string {
  if (verdict === 'natural') {
    return `It measures ${stretch.value.toFixed(2)}. A photo like this one can measure anything from ${untouched.low.toFixed(2)} to ${untouched.high.toFixed(2)} with nothing done to it.`;
  }
  const wrongly = (verdict === 'wider' ? called_wider : called_narrower)['1.0'];
  return `In our test, one in ${Math.round(1 / wrongly)} untouched photos got this answer too. Undo the stretch and see which furniture looks right to you.`;
}

/** The examples were cut out of 360° photos, so what the camera did is known exactly. */
export function truthWords({ lens, stretch }: { lens: number; stretch: number }): string {
  return `We know the truth about this one: ${lens} mm, ${stretch === 1 ? 'and never stretched' : `then made ${widerWords(stretch)}`}.`;
}

export interface NumberRow { name: string; value: string; range: string }

export function numbersOf(reading: Reading, note: LensNote | null): NumberRow[] {
  const { lens, trueShape, fileShape, stretch } = reading;
  const row = (name: string, of: Ranged, say: (value: number) => string, unit = ''): NumberRow =>
    ({ name, value: say(of.value) + unit, range: `${say(of.low)} to ${say(of.high)}` });
  const depth = { value: depthFactor(shown(lens.value)), low: depthFactor(shown(lens.high)), high: depthFactor(shown(lens.low)) };
  const whole = (mm: number) => String(shown(mm)), one = (value: number) => value.toFixed(1), two = (value: number) => value.toFixed(2);
  return [
    row('Lens', lens, whole, ' mm'),
    row('Depth beside a normal phone photo', depth, one, 'x'),
    row('Shape when taken', trueShape, two),
    { name: 'Shape of the file', value: two(fileShape), range: '' },
    row('Stretch', stretch, two),
    { name: "The camera's own note", value: noteWords(note, reading), range: '' },
  ];
}

/** What the ranges are set to do, and how well the one of the lens did it in the final test. */
export function rangeWords(): string {
  return `The smaller numbers are ranges. They should hold the truth for ${model.range.share * 10} photos in 10. In our test, the lens was inside its range for ${Math.round(in_range[0] * 10)} in 10.`;
}

/** The lens the camera noted next to the one in the picture. A cut photo rightly reads longer than its note. */
export function noteWords(note: LensNote | null, { lens }: Reading): string {
  if (!note?.lensMm) return 'None in the file. Most websites remove it.';
  const noted = `${Math.round(note.lensMm)} mm`;
  if (note.lensMm < lens.low) return `${noted}. A photo that was cut smaller reads longer than that.`;
  return note.lensMm > lens.high ? `${noted}. The picture itself looks wider.` : `${noted}. That fits.`;
}

/** What is wrong with a file, and the way on. */
export function faultWords(fault: Fault, width: number, height: number): Words {
  const size = `${width.toLocaleString('en')} x ${height.toLocaleString('en')} pixels`;
  switch (fault) {
    case 'empty': return { title: 'This file is empty.', way: 'Save the photo again, then choose the new file.' };
    case 'not a photo': return { title: 'This file is not a photo.', way: 'Choose a JPEG, PNG, WebP or AVIF file.' };
    case 'heic': return { title: 'This browser cannot open HEIC photos.', way: 'Save the photo as a JPEG first. Taking a screenshot of it also works.' };
    case 'broken': return { title: 'This photo is damaged.', way: 'Download or save it again, then choose the new file.' };
    case 'tiny': return { title: `This photo is too small: ${size}.`, way: `Open the large version of it. Each side needs at least ${SMALLEST_SIDE} pixels.` };
    case 'huge': return { title: `This photo is too large: ${size}.`, way: `Make it smaller first. Anything up to ${MOST_PIXELS / 1e6} megapixels works.` };
  }
}

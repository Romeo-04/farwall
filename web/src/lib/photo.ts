/** Opens whatever file a visitor hands over, or says what is wrong with it. Runs in the worker. */
import { type LensNote, readNote } from './lens-note.ts';
import { type Picture, copySize } from './look.ts';
import { headOf } from './photo-head.ts';
import { ROWS_AT_ONCE, type Rows, squeeze } from './squeeze.ts';

export type Fault = 'empty' | 'not a photo' | 'heic' | 'broken' | 'tiny' | 'huge';
export class PhotoFault extends Error {
  constructor(readonly fault: Fault, readonly width = 0, readonly height = 0) { super(fault); }
}

export interface Photo {
  width: number;
  height: number;
  /** What the camera wrote into the file, if it did. */
  note: LensNote | null;
  /** The copy both looks use. */
  copy: Picture;
}

/** Room enough for the camera's note and the size, which can stand behind it. */
const HEAD_BYTES = 512 * 1024;
/** Below this the model would see blocks. */
export const SMALLEST_SIDE = 160;
/** Opening more would fill the memory of a phone. */
export const MOST_PIXELS = 120e6;

export async function openPhoto(file: Blob): Promise<Photo> {
  if (file.size === 0) throw new PhotoFault('empty');
  const start = new Uint8Array(await file.slice(0, HEAD_BYTES).arrayBuffer()), head = headOf(start);
  if (head.width * head.height > MOST_PIXELS) throw new PhotoFault('huge', head.width, head.height);
  let photo: ImageBitmap;
  try {
    photo = await createImageBitmap(file, { colorSpaceConversion: 'none' }); // Turned upright, colours as they are in the file.
  } catch {
    throw new PhotoFault(head.kind === 'heic' ? 'heic' : head.kind === 'other' ? 'not a photo' : 'broken');
  }
  try {
    const { width, height } = photo;
    if (Math.min(width, height) < SMALLEST_SIDE) throw new PhotoFault('tiny', width, height);
    return { width, height, note: readNote(start), copy: copyOf(photo) };
  } finally {
    photo.close();
  }
}

/** A few rows at a time, so a large photo is never in memory twice. */
function copyOf(photo: ImageBitmap): Picture {
  const { width, height } = photo, [toWidth, toHeight] = copySize(width, height);
  const strip = new OffscreenCanvas(width, Math.min(height, ROWS_AT_ONCE));
  const pen = strip.getContext('2d', { willReadFrequently: true })!;
  pen.imageSmoothingEnabled = false;
  const rows: Rows = (from, count) => {
    pen.fillStyle = '#fff'; // Behind see-through parts, as on a page.
    pen.fillRect(0, 0, width, count);
    pen.drawImage(photo, 0, from, width, count, 0, 0, width, count);
    return pen.getImageData(0, 0, width, count).data;
  };
  const colours = squeeze(rows, width, height, toWidth, toHeight), data = new Uint8ClampedArray(toWidth * toHeight * 4);
  for (let from = 0, to = 0; from < colours.length; from += 3, to += 4) {
    for (let c = 0; c < 3; c++) data[to + c] = colours[from + c] * 255;
    data[to + 3] = 255;
  }
  return { width: toWidth, height: toHeight, data };
}

/**
 * The lens a camera wrote into its own file, as a 35 mm-equivalent focal length.
 * Only the lens, the camera model, the software name and the size are read. The place, the owner and
 * serial numbers stay in the file. The Python twin is ml/farwall/lensnote.py.
 */

import { FILM_DIAGONAL_MM } from './geometry.ts';

export interface LensNote { lensMm: number | null; camera: string; software: string }

export interface CameraFields {
  FocalLength?: number; FocalLengthIn35mmFilm?: number; PixelXDimension?: number; PixelYDimension?: number;
  FocalPlaneXResolution?: number; FocalPlaneResolutionUnit?: number; Model?: string;
}

const NUMBER_TAGS: Record<number, Exclude<keyof CameraFields, 'Model'>> = {
  0x920a: 'FocalLength', 0xa405: 'FocalLengthIn35mmFilm', 0xa002: 'PixelXDimension', 0xa003: 'PixelYDimension',
  0xa20e: 'FocalPlaneXResolution', 0xa210: 'FocalPlaneResolutionUnit',
};
const UNIT_MM: Record<number, number> = { 2: 25.4, 3: 10, 4: 1, 5: 0.001 };

// Canon's EOS cameras do not write the 35 mm value. Their sensors come in three sizes.
const CANON_FULL_FRAME = ['EOS 5D', 'EOS 6D', 'EOS-1DS', 'EOS-1D X', 'EOS R', 'EOS RP'];
const CANON_FULL_FRAME_NOT = ['EOS R7', 'EOS R10', 'EOS R50', 'EOS R100'];

export function lensFromFields(fields: CameraFields): number | null {
  const written = fields.FocalLengthIn35mmFilm ?? 0;
  if (written >= 6 && written <= 1200) return written;
  const focal = fields.FocalLength ?? 0;
  const diagonal = sensorDiagonal(fields);
  return focal > 0 && diagonal !== null ? (focal * FILM_DIAGONAL_MM) / diagonal : null;
}

function sensorDiagonal(fields: CameraFields): number | null {
  const model = (fields.Model ?? '').toUpperCase();
  const has = (name: string) => model.includes(name);
  if (has('EOS') && !has('EOS M')) {
    if (CANON_FULL_FRAME.some(has) && !CANON_FULL_FRAME_NOT.some(has)) return FILM_DIAGONAL_MM;
    return FILM_DIAGONAL_MM / (has('EOS-1D') ? 1.3 : 1.62);
  }
  const unit = UNIT_MM[fields.FocalPlaneResolutionUnit ?? 0];
  const { FocalPlaneXResolution: density, PixelXDimension: across, PixelYDimension: updown } = fields;
  if (!density || !unit || !across || !updown) return null;
  const width = (Math.max(across, updown) / density) * unit;
  const diagonal = width * Math.hypot(1, Math.min(across, updown) / Math.max(across, updown));
  return diagonal >= 5.5 && diagonal <= 45 ? diagonal : null;
}

/** Read the note from the first bytes of a photo. Null when there is none, or it cannot be read. */
export function readNote(start: Uint8Array): LensNote | null {
  try {
    const block = findExif(start);
    return block && readFields(block);
  } catch {
    return null; // A damaged note is the same as no note.
  }
}

/** The camera's note sits in its own block. JPEG, PNG and WebP each keep it in a different place. */
function findExif(file: Uint8Array): DataView | null {
  const at = new DataView(file.buffer, file.byteOffset, file.byteLength);
  const text = (from: number, count: number) => String.fromCharCode(...file.subarray(from, from + count));
  const block = (from: number, count: number) => new DataView(file.buffer, file.byteOffset + from, Math.min(count, file.length - from));
  if (file.length < 12) return null;
  if (at.getUint16(0) === 0xffd8) {
    let place = 2;
    while (place + 10 < file.length && file[place] === 0xff) {
      const size = at.getUint16(place + 2);
      if (file[place + 1] === 0xe1 && text(place + 4, 4) === 'Exif') return block(place + 10, size - 8);
      if (file[place + 1] === 0xda || size < 2) return null; // The picture itself starts here.
      place += 2 + size;
    }
  } else if (text(1, 3) === 'PNG') {
    for (let place = 8; place + 8 < file.length; place += 12 + at.getUint32(place)) {
      if (text(place + 4, 4) === 'eXIf') return block(place + 8, at.getUint32(place));
    }
  } else if (text(0, 4) === 'RIFF' && text(8, 4) === 'WEBP') {
    for (let place = 12; place + 8 < file.length;) {
      const size = at.getUint32(place + 4, true);
      if (text(place, 4) === 'EXIF') {
        const skip = text(place + 8, 4) === 'Exif' ? 6 : 0;
        return block(place + 8 + skip, size - skip);
      }
      place += 8 + size + (size % 2);
    }
  }
  return null;
}

/** Walk the two lists that hold camera facts. Every value outside the wanted few is skipped unread. */
function readFields(block: DataView): LensNote | null {
  const little = block.getUint16(0) === 0x4949;
  if (!little && block.getUint16(0) !== 0x4d4d) return null;
  const u16 = (at: number) => block.getUint16(at, little);
  const u32 = (at: number) => block.getUint32(at, little);
  const fields: CameraFields = {};
  let software = '';

  const number = (entry: number) => {
    const kind = u16(entry + 2);
    if (kind === 3) return u16(entry + 8);
    if (kind === 4) return u32(entry + 8);
    if (kind === 5) { const place = u32(entry + 8); return u32(place) / (u32(place + 4) || 1); }
    return 0;
  };
  const words = (entry: number) => {
    const count = Math.min(u32(entry + 4), 80);
    const from = u32(entry + 4) <= 4 ? entry + 8 : u32(entry + 8);
    let out = '';
    for (let i = 0; i < count && block.getUint8(from + i); i++) out += String.fromCharCode(block.getUint8(from + i));
    return out.trim();
  };
  const entries = (list: number, visit: (tag: number, entry: number) => void) => {
    const count = Math.min(u16(list), 200);
    for (let i = 0; i < count; i++) visit(u16(list + 2 + 12 * i), list + 2 + 12 * i);
  };

  let inner = 0;
  entries(u32(4), (tag, entry) => {
    if (tag === 0x0110) fields.Model = words(entry);
    if (tag === 0x0131) software = words(entry);
    if (tag === 0x8769) inner = u32(entry + 8);
  });
  if (inner) entries(inner, (tag, entry) => { if (tag in NUMBER_TAGS) fields[NUMBER_TAGS[tag]] = number(entry); });
  return { lensMm: lensFromFields(fields), camera: fields.Model ?? '', software };
}

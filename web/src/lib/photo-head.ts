/** What the first bytes of a file say about it: its kind and its size. Nothing is decoded. */

export type Kind = 'jpeg' | 'png' | 'webp' | 'gif' | 'avif' | 'heic' | 'other';
/** The size is 0 when the first bytes do not hold it. */
export interface Head { kind: Kind; width: number; height: number }

export function headOf(start: Uint8Array): Head {
  const kind = kindOf(start);
  try {
    const [width, height] = sizeOf(kind, new DataView(start.buffer, start.byteOffset, start.byteLength));
    return { kind, width, height };
  } catch {
    return { kind, width: 0, height: 0 }; // The file stops too early. Opening it will tell.
  }
}

const text = (from: Uint8Array, at: number, count: number) => String.fromCharCode(...from.subarray(at, at + count));

function kindOf(start: Uint8Array): Kind {
  if (start[0] === 0xff && start[1] === 0xd8) return 'jpeg';
  if (text(start, 1, 3) === 'PNG') return 'png';
  if (text(start, 0, 3) === 'GIF') return 'gif';
  if (text(start, 0, 4) === 'RIFF' && text(start, 8, 4) === 'WEBP') return 'webp';
  if (text(start, 4, 4) !== 'ftyp') return 'other';
  const brand = text(start, 8, 4);
  if (/^avi[fs]$/.test(brand)) return 'avif';
  return /^(hei|hev|mif1|msf1)/.test(brand) ? 'heic' : 'other';
}

function sizeOf(kind: Kind, at: DataView): [number, number] {
  if (kind === 'png') return [at.getUint32(16), at.getUint32(20)];
  if (kind === 'gif') return [at.getUint16(6, true), at.getUint16(8, true)];
  if (kind === 'webp') return webpSize(at);
  if (kind !== 'jpeg') return [0, 0];
  for (let place = 2; at.getUint8(place) === 0xff; place += 2 + at.getUint16(place + 2)) {
    const mark = at.getUint8(place + 1);
    // The frame headers. C4, C8 and CC share their range but are tables.
    if (mark >= 0xc0 && mark <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(mark)) return [at.getUint16(place + 7), at.getUint16(place + 5)];
  }
  return [0, 0];
}

function webpSize(at: DataView): [number, number] {
  const u24 = (place: number) => at.getUint16(place, true) + at.getUint8(place + 2) * 65536;
  switch (at.getUint32(12)) {
    case 0x56503858: return [u24(24) + 1, u24(27) + 1]; // VP8X
    case 0x5650384c: { const bits = at.getUint32(21, true); return [(bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1]; } // VP8L
    case 0x56503820: return [at.getUint16(26, true) & 0x3fff, at.getUint16(28, true) & 0x3fff]; // VP8, with a space
    default: return [0, 0];
  }
}

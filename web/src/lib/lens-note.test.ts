import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import shared from '../../../contract/lens-note-cases.json';
import { lensFromFields, readNote } from './lens-note.ts';

const example = new Uint8Array(readFileSync(resolve(import.meta.dirname, '../../../contract/photo-with-note.jpg')));

describe('the lens that follows from what the camera wrote', () => {
  for (const c of shared.cases) {
    it(c.name, () => {
      const lens = lensFromFields(c.fields);
      if (c.lens_mm === null) expect(lens).toBeNull();
      else expect(Math.abs(lens! - c.lens_mm)).toBeLessThanOrEqual(shared.tolerance_mm);
    });
  }
});

describe('reading the note out of a file', () => {
  it('finds the lens and the camera', () => {
    expect(readNote(example)).toEqual({ lensMm: 13, camera: 'Example Phone 1', software: 'Example 1.0' });
  });

  it('reads files written the other way round (big-endian)', () => {
    expect(readNote(bigEndianPhoto())).toMatchObject({ lensMm: 26, camera: 'Big' });
  });

  it('says nothing for a photo without a note', () => {
    expect(readNote(new Uint8Array([0xff, 0xd8, 0xff, 0xd9]))).toBeNull();
    expect(readNote(new Uint8Array(0))).toBeNull();
    expect(readNote(new TextEncoder().encode('not a photo at all'))).toBeNull();
  });

  it('survives a file cut off or damaged at any byte', () => {
    for (let end = 0; end < 900; end += 1) expect(() => readNote(example.subarray(0, end))).not.toThrow();
    for (let at = 2; at < 600; at += 1) {
      const broken = example.slice();
      broken[at] = 0xff;
      expect(() => readNote(broken)).not.toThrow();
    }
  });
});

/** A JPEG that holds only a note, with the byte order Pillow does not write. */
function bigEndianPhoto(): Uint8Array {
  const tiff: number[] = [];
  const put16 = (n: number) => tiff.push(n >> 8, n & 255);
  const put32 = (n: number) => { put16(n >>> 16); put16(n & 0xffff); };
  tiff.push(0x4d, 0x4d); put16(42); put32(8);
  put16(2); // Two entries: the model name and the place of the inner list.
  put16(0x0110); put16(2); put32(4); tiff.push(0x42, 0x69, 0x67, 0);
  put16(0x8769); put16(4); put32(1); put32(38);
  put32(0);
  put16(1); put16(0xa405); put16(3); put32(1); put16(26); put16(0); put32(0);
  const body = [0x45, 0x78, 0x69, 0x66, 0, 0, ...tiff];
  const size = body.length + 2;
  return new Uint8Array([0xff, 0xd8, 0xff, 0xe1, size >> 8, size & 255, ...body, 0xff, 0xd9]);
}

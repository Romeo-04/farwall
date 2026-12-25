import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { headOf } from './photo-head.ts';

const example = new Uint8Array(readFileSync(resolve(import.meta.dirname, '../../../contract/photo-with-note.jpg')));
const bytes = (...parts: (string | number[])[]) => new Uint8Array(parts.flatMap((part) => typeof part === 'string' ? [...part].map((c) => c.charCodeAt(0)) : part));

describe('the kind and size of a file from its first bytes', () => {
  it('finds the size behind the camera note of a JPEG', () => expect(headOf(example)).toEqual({ kind: 'jpeg', width: 64, height: 48 }));

  it.each([
    ['png', bytes([0x89], 'PNG', [13, 10, 26, 10, 0, 0, 0, 13], 'IHDR', [0, 0, 0xc3, 0x50, 0, 0, 1, 0]), 50000, 256],
    ['gif', bytes('GIF89a', [0x20, 3, 0x58, 2]), 800, 600],
    ['webp', bytes('RIFF', [0, 0, 0, 0], 'WEBPVP8X', [10, 0, 0, 0, 0, 0, 0, 0, 0x7f, 7, 0, 0x37, 4, 0]), 1920, 1080],
    ['webp', bytes('RIFF', [0, 0, 0, 0], 'WEBPVP8 ', [0, 0, 0, 0, 0, 0, 0, 0x9d, 1, 0x2a, 0x20, 3, 0x58, 2]), 800, 600],
    ['webp', bytes('RIFF', [0, 0, 0, 0], 'WEBPVP8L', [0, 0, 0, 0, 0x2f, 0x1f, 0xc3, 0x95, 0]), 800, 600],
  ])('reads a %s', (kind, file, width, height) => expect(headOf(file)).toEqual({ kind, width, height }));

  it.each([['avif', 'avif'], ['heic', 'heic'], ['heix', 'heic'], ['mif1', 'heic'], ['isom', 'other']])('knows the brand %s', (brand, kind) =>
    expect(headOf(bytes([0, 0, 0, 24], 'ftyp', brand)).kind).toBe(kind));

  it('has no answer for other files, and never throws', () => {
    expect(headOf(bytes('%PDF-1.7 and more text')).kind).toBe('other');
    expect(headOf(new Uint8Array(0))).toEqual({ kind: 'other', width: 0, height: 0 });
    for (let end = 0; end < example.length; end++) expect(() => headOf(example.subarray(0, end))).not.toThrow();
  });
});

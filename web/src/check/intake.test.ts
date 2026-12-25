import { describe, expect, it } from 'vitest';
import { broughtBy } from './intake.ts';

const data = (files: File[], texts: Record<string, string> = {}) =>
  ({ files: files as unknown as FileList, getData: (kind: string) => texts[kind] ?? '' });
const photo = new File(['x'], 'room.jpg', { type: 'image/jpeg' }), letter = new File(['x'], 'letter.pdf', { type: 'application/pdf' });

describe('what was handed over', () => {
  it('takes the first photo, also from between other files', () => expect(broughtBy(data([letter, photo]))).toEqual({ file: photo }));
  it('hands on a file that is no photo, so the reader can say what is wrong with it', () => expect(broughtBy(data([letter]))).toEqual({ file: letter }));
  it('prefers the picture when a web page gives both', () => expect(broughtBy(data([photo], { 'text/uri-list': 'https://example.org/room.jpg' }))).toEqual({ file: photo }));
  it.each([['text/uri-list', 'https://example.org/room.jpg'], ['text/plain', ' www.example.org/room '], ['text/plain', 'data:image/png;base64,AAAA']])(
    'knows a link in %s', (kind, text) => expect(broughtBy(data([], { [kind]: text }))).toBe('link'));
  it('leaves ordinary text alone', () => expect(broughtBy(data([], { 'text/plain': 'see https://example.org for more' }))).toBeNull());
  it('leaves nothing alone', () => expect(broughtBy(null)).toBeNull());
});

import { expect, it } from 'vitest';
import { lensWords, zoomWords } from './words.ts';

it.each([
  [13, "13 mm, a phone's 0.5x camera. The room looks 2.0 times as deep as in a normal phone photo."],
  [13.4, "13 mm, a phone's 0.5x camera. The room looks 2.0 times as deep as in a normal phone photo."], // 26 / 13, not 26 / 13.4.
  [18.3, '18 mm, a wide lens. The room looks 1.4 times as deep as in a normal phone photo.'],
  [26, "26 mm, a phone's main camera. The room looks as deep as it usually does."],
  [35, '35 mm, a longer lens. The room looks a little shallower than in a normal phone photo.'],
])('says %d mm in words', (mm, words) => expect(lensWords(mm)).toBe(words));

it('says what a zoomed photo shows', () => expect(zoomWords(26)).toBe("What a phone's main camera shows from the same spot."));

import { describe, expect, it } from 'vitest';
import model from '../../../contract/model.json';
import shared from '../../../contract/reading-cases.json';
import tested from '../../../ml/results/page.json';
import type { Answer } from './look.ts';
import { type Reading, faultWords, lensLine, noteWords, numbersOf, opening, rangeWords, readingOf, stretchHint, stretchWords, truthWords, widerWords } from './reading.ts';

/** An answer that reads as `shape` once the lean is out of it. */
const leaning = (shape: number) => Math.exp(model.lean.shift + model.lean.slope * Math.log(shape));
const answer = (changes: Partial<Answer> = {}): Answer => ({ lens: 14, lensSpread: 0.1, trueShape: leaning(1.33), shapeSpread: 0.08, room: 0.98, ...changes });

describe('from an answer to a reading', () => {
  for (const { name, answer: said, readings } of shared.cases) {
    it(`reads the same as Python for three files of ${name}`, () => {
      for (const { file_shape, lens, true_shape, stretch, verdict, is_room } of readings) {
        const read = readingOf({ lens: said.lens_mm, lensSpread: said.lens_spread, trueShape: said.true_shape, shapeSpread: said.shape_spread, room: said.room }, file_shape);
        for (const [mine, theirs] of [[read.lens, lens], [read.trueShape, true_shape], [read.stretch, stretch]] as const) {
          for (const edge of ['value', 'low', 'high'] as const) expect(mine[edge]).toBeCloseTo(theirs[edge], 6);
        }
        expect([read.verdict, read.doubt !== 'no room']).toEqual([verdict, is_room]);
      }
      expect(new Set(readings.map((one) => one.verdict)).size).toBe(3);
    });
  }

  it('puts each number in the middle of its range, by ratio', () => {
    const { lens, trueShape } = readingOf(answer(), 1.33);
    expect(lens.value).toBe(14);
    expect(lens.high / 14).toBeCloseTo(14 / lens.low);
    expect(Math.log(lens.high / 14)).toBeCloseTo(0.1 * model.range.lens);
    expect(Math.log(trueShape.high / 1.33)).toBeCloseTo(0.08 * model.range.shape);
  });

  it('turns the range around for the stretch: a narrower photo was stretched more', () => {
    const { stretch, trueShape } = readingOf(answer(), 1.6);
    expect(stretch.value).toBeCloseTo(1.6 / 1.33);
    expect(stretch.low).toBeCloseTo(1.6 / trueShape.high);
    expect(stretch.low).toBeLessThan(stretch.high);
  });

  it.each([[1.33, 'natural'], [1.36, 'natural'], [1.33 * Math.exp(0.08 * model.verdict.wider * 1.01), 'wider'], [1.33 * Math.exp(0.08 * model.verdict.narrower * 1.01), 'narrower']])(
    'a file of shape %f is called %s', (shape, verdict) => expect(readingOf(answer(), shape).verdict).toBe(verdict));

  it('calls a stretch only when it is sure enough for this photo', () => {
    const shape = 1.33 * Math.exp(0.08 * model.verdict.wider * 1.2);
    expect(readingOf(answer(), shape).verdict).toBe('wider');
    expect(readingOf(answer({ shapeSpread: 0.16 }), shape).verdict).toBe('natural');
  });

  it('knows how far this photo could read from 1 without any change', () => {
    const { untouched } = readingOf(answer(), 1.33);
    for (const [edge, verdict] of [[untouched.high, 'wider'], [untouched.low, 'narrower']] as const) {
      expect(readingOf(answer(), 1.33 * (1 + (edge - 1) * 0.98)).verdict).toBe('natural');
      expect(readingOf(answer(), 1.33 * (1 + (edge - 1) * 1.02)).verdict).toBe(verdict);
    }
  });

  it('knows what it has not learned', () => {
    expect(readingOf(answer(), 1.33).doubt).toBeNull();
    expect(readingOf(answer({ room: 0.05 }), 1.33).doubt).toBe('no room');
    for (const shape of [3, 0.3]) expect(readingOf(answer(), shape).doubt).toBe('too long');
  });
});

describe('words', () => {
  const reading = (changes: Partial<Reading>): Reading => ({ ...readingOf(answer(), 1.33), ...changes });

  it.each([[1.184, '18% wider'], [0.9, '10% narrower'], [1.004, 'as wide as it was']])('says a stretch of %f', (stretch, words) => expect(widerWords(stretch)).toBe(words));

  it('opens with what the lens does to the room', () => {
    const at = (mm: number) => opening(reading({ lens: { value: mm, low: mm * 0.8, high: mm * 1.2 } })).title;
    expect(at(13.6)).toBe('This room looks about 1.9 times as deep as in a normal phone photo.'); // 26 / 14, the number on the screen.
    expect(at(26)).toBe('This room looks as deep as it usually does.');
    expect(at(40)).toBe('This room looks a little shallower than in a normal phone photo.');
  });

  it('claims nothing about the depth when it is in doubt', () => {
    for (const [doubt, words] of [['no room', /not look like a room/], ['too long', /panorama/]] as const) {
      const { title, way } = opening(reading({ doubt }));
      expect(title).toMatch(words);
      expect(title + way).not.toMatch(/\d|deep/);
    }
  });

  it.each([
    [14, 12, 16.2, "The lens was about 14 mm, as wide as a phone's 0.5x camera. Most likely between 12 and 16 mm."],
    [18.4, 16, 21, "The lens was about 18 mm, wider than a phone's main camera. Most likely between 16 and 21 mm."],
    [26, 22, 31, "The lens was about 26 mm, like a phone's main camera. Most likely between 22 and 31 mm."],
    [40, 39.8, 40.3, "The lens was about 40 mm, longer than a phone's main camera."],
  ])('names a lens of %f mm and how sure that is', (value, low, high, words) => expect(lensLine(reading({ lens: { value, low, high } })).replaceAll('\u00a0', ' ')).toBe(words));

  it('says how much a verdict is worth', () => {
    // What the final test counted, which is not the 5 in 100 that the limit was set for.
    for (const [verdict, wrongly] of [['wider', tested.called_wider['1.0']], ['narrower', tested.called_narrower['1.0']]] as const) {
      const [, rate] = /^In our test, one in (\d+) untouched photos got this answer too\./.exec(stretchHint(reading({ verdict })))!;
      expect(1 / Number(rate)).toBeCloseTo(wrongly, 2);
    }
    const natural = reading({ verdict: 'natural', stretch: { value: 1.042, low: 1, high: 1.1 }, untouched: { low: 0.874, high: 1.137 } });
    expect(stretchHint(natural)).toBe('It measures 1.04. A photo like this one can measure anything from 0.87 to 1.14 with nothing done to it.');
  });

  it('says what the ranges promise and what they kept', () => {
    expect(rangeWords()).toBe(`The smaller numbers are ranges. They should hold the truth for 8 photos in 10. In our test, the lens was inside its range for ${Math.round(tested.in_range[0] * 10)} in 10.`);
  });

  it('never says "fake" and never blames anyone', () => {
    const blame = /fake|lie|mislead|cheat|trick|host|seller/i;
    for (const verdict of ['wider', 'narrower', 'natural'] as const) expect(stretchWords(reading({ verdict })) + stretchHint(reading({ verdict }))).not.toMatch(blame);
  });

  it('tells the truth about an example', () => {
    expect(truthWords({ lens: 13, stretch: 1 })).toBe('We know the truth about this one: 13 mm, and never stretched.');
    expect(truthWords({ lens: 26, stretch: 1.2 })).toBe('We know the truth about this one: 26 mm, then made 20% wider.');
  });

  it('lists every number with its range', () => {
    const rows = numbersOf(reading({ lens: { value: 14, low: 11.6, high: 16.9 }, fileShape: 1.6, stretch: { value: 1.2, low: 1.1, high: 1.3 } }), null);
    expect(rows.map((row) => row.name)).toEqual(['Lens', 'Depth beside a normal phone photo', 'Shape when taken', 'Shape of the file', 'Stretch', "The camera's own note"]);
    expect(rows[0]).toMatchObject({ value: '14 mm', range: '12 to 17' });
    expect(rows[1]).toMatchObject({ value: '1.9x', range: '1.5 to 2.2' }); // 26 / 17 and 26 / 12, the numbers on the screen.
    expect(rows[3]).toMatchObject({ value: '1.60', range: '' });
    expect(rows[4].value).toBe('1.20');
  });

  it('sets the camera note beside the picture', () => {
    const lens = { value: 20, low: 17, high: 24 }, note = (lensMm: number | null) => ({ lensMm, camera: '', software: '' });
    expect(noteWords(null, reading({ lens }))).toMatch(/^None/);
    expect(noteWords(note(null), reading({ lens }))).toMatch(/^None/);
    expect(noteWords(note(19.4), reading({ lens }))).toBe('19 mm. That fits.');
    expect(noteWords(note(13), reading({ lens }))).toMatch(/cut smaller/);
    expect(noteWords(note(35), reading({ lens }))).toMatch(/looks wider/);
  });

  it('says what is wrong with a file and what to do about it', () => {
    for (const fault of ['empty', 'not a photo', 'heic', 'broken', 'tiny', 'huge'] as const) {
      const { title, way } = faultWords(fault, 14000, 9000);
      expect(title).toMatch(/^This .+\.$/);
      expect(way.length).toBeGreaterThan(20);
    }
    expect(faultWords('huge', 14000, 9000).title).toContain('14,000 x 9,000');
  });
});

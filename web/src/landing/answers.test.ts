import { readFileSync } from 'node:fs';
import { expect, test } from 'vitest';
import readings from '../../../contract/readings.json';
import truths from '../check/examples.json';
import { withAnswers } from './answers.ts';

const KITCHEN = { lens: [26.6, 21.4, 33.1], true_shape: [1.331, 1.2, 1.5], file_shape: 1.6, stretch: [1.202, 1.067, 1.333], first_shape: 1.3 };
const MADE_UP = { model: 'abc', examples: { kitchen: KITCHEN } }, TRUTHS = [{ id: 'loft', lens: 13, stretch: 1 }, { id: 'kitchen', lens: 28, stretch: 1.3 }];

test('every answer lands in its own cell, with its range', () => {
  const html = withAnswers('<dd data-answer="lens"></dd><dd data-answer="stretch"></dd><dd data-answer="file"></dd><b class="a" data-answer="truth"></b>', MADE_UP, TRUTHS);
  expect(html).toBe('<dd data-answer="lens">27 mm <span>21 to 33</span></dd><dd data-answer="stretch">1.20 <span>1.07 to 1.33</span></dd>'
    + '<dd data-answer="file">1.60</dd><b class="a" data-answer="truth">The truth: 28 mm, stretched to 1.30 times its width.</b>');
});

test('a cell nobody can fill stops the build', () => {
  expect(() => withAnswers('<dd data-answer="depth"></dd>', MADE_UP, TRUTHS)).toThrow('depth');
});

test('the page has a cell for each answer, and none stays empty', () => {
  const page = withAnswers(readFileSync(new URL('../../index.html', import.meta.url), 'utf8'), readings, truths);
  for (const name of ['lens', 'shape', 'file', 'stretch', 'truth']) expect(page).toMatch(new RegExp(`data-answer="${name}"[^>]*>[^<]`));
});

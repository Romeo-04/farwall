import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type Dot, SCALE, along, nearest, sentenceOf, typical } from './dots.ts';
import { type Results, chartHtml, dotsOf, ofModel, resultsHtml, tableHtml } from './results.ts';

const made: Results = {
  model: 'abc',
  counts: { lens_photos: 4, lens_people: 3, very_wide: 1, stretch_photos: 9, stretch_people: 8 },
  bytes: { farwall: 5_000_000, litecalib: 107_000_000, geocalib: 116_000_000 },
  lens: {
    farwall: { miss: [0.084, 0.07, 0.12], even_miss: [0.1, 0.08, 0.13], wide_found: 1, wide_wrongly: 0 },
    litecalib: { miss: [0.06, 0.04, 0.08], even_miss: [0.101, 0.06, 0.1], wide_found: 1, wide_wrongly: 2 },
    geocalib: { miss: [0.07, 0.06, 0.1], even_miss: [0.12, 0.07, 0.1], wide_found: 0, wide_wrongly: 0 },
    always: { miss: [0.01, 0, 0], even_miss: [0.31, 0.3, 0.33], wide_found: 0, wide_wrongly: 0 },
  },
  in_range: [0.803, 0.7, 0.9],
  stretch: { farwall: [0.804, 0.78, 0.82], litecalib: [0.496, 0.47, 0.53] },
  called_wider: { '1.0': 0.052, '1.1': 0.17, '1.2': 0.413, '1.3': 0.58 },
  dots: [[13, 13.4, 12, 15], [24, 30, 25, 36.4], [26, 27, 23, 31], [50, 48, 40, 60]],
};
const dots = dotsOf(made);
const cells = (html: string, row: string) => [...html.slice(html.indexOf(row)).split('</tr>')[0].matchAll(/<td[^>]*?(class="best")?>(.*?)<\/td>/g)].map(([, best, text]) => (best ? '*' : '') + text.replace(/<small>.*/, ''));

describe('the dots', () => {
  it('puts equal ratios at equal distances', () => {
    expect([SCALE.from, 24, SCALE.to].map(along)).toEqual([0, 50, 100].map((v) => expect.closeTo(v)));
    expect(along(26) - along(13)).toBeCloseTo(along(70) - along(35));
  });
  it('says one photo in whole numbers', () => {
    expect(sentenceOf(dots[1])).toBe('The camera noted 24 mm. Farwall read 30 mm, most likely 25 to 36.');
  });
  it('finds the dot that is meant, and none when the pointer is far from all', () => {
    const at = ({ noted, lens }: Dot) => [along(noted) * 6, (100 - along(lens)) * 6] as const;
    dots.forEach((dot, i) => expect(nearest(dots, at(dot)[0] + 9, at(dot)[1] - 7, 600)).toBe(i));
    expect(nearest(dots, 580, 580, 600)).toBeUndefined();
  });
  it('shows the typical photo first, not the best one', () => expect(typical(dots)).toBe(2));
});

describe('the results in the page', () => {
  it('draws one dot for each photo, with its own numbers', () => {
    const html = chartHtml(dots, 2);
    expect([...html.matchAll(/data-dot="([^"]*)"/g)].map(([, numbers]) => numbers)).toEqual(['13 13.4 12 15', '24 30 25 36.4', '26 27 23 31', '50 48 40 60']);
    expect(html).toContain('max="3" value="2"');
  });
  it('marks the best tool of each row, and never the one that does not look', () => {
    const html = tableHtml(made);
    expect(cells(html, 'Typical miss')).toEqual(['8%', '*6%', '7%', '1%']);
    expect(cells(html, 'The same, with')).toEqual(['*10%', '*10%', '12%', '31%']); // Equal on the page, so both are best.
    expect(cells(html, 'Picks the stretched')).toEqual(['*80', '50', 'cannot tell', '50']);
    expect(cells(html, 'To download')).toEqual(['*5 MB', '107 MB', '116 MB', 'nothing']);
  });
  it('holds nothing the page rules forbid: no inline style, no script', () => {
    expect(resultsHtml(made)).not.toMatch(/style=|<script|\son\w+=/);
  });
  it('writes numbers, never "undefined"', () => expect(resultsHtml(made)).not.toMatch(/undefined|NaN|Infinity/));
});

describe('results of another model', () => {
  it('stop the build', () => {
    expect(ofModel(made, 'abc', 'page.json')).toBe(made);
    expect(() => ofModel(made, 'def', 'page.json')).toThrow(/page\.json .* another model/);
  });
});

describe('the real results', () => {
  const real = (): Results => JSON.parse(readFileSync(new URL('../../../ml/results/page.json', import.meta.url), 'utf8'));
  it('has every dot inside the chart', () => {
    for (const { noted, lens } of dotsOf(real())) for (const mm of [noted, lens]) expect(mm > SCALE.from && mm < SCALE.to, `${mm} mm`).toBe(true);
  });
  it('backs what the page says about the other tools', () => {
    const { bytes, stretch, lens } = real();
    expect(Math.min(bytes.litecalib, bytes.geocalib) / bytes.farwall).toBeGreaterThan(10); // "times smaller", "too large to load with a page"
    expect(stretch.litecalib[1], 'it cannot tell a stretched photo').toBeLessThan(0.55);
    expect(stretch.geocalib).toBeUndefined();
    for (const tool of ['litecalib', 'geocalib']) for (const key of ['miss', 'even_miss'] as const) {
      expect(lens[tool][key][0], `${tool} reads a lens better`).toBeLessThan(lens.farwall[key][0]);
    }
  });
  it('backs what the page says about the photos taken near 26 mm', () => {
    const near = dotsOf(real()).filter(({ noted }) => noted > 24.5 && noted <= 30).length / real().dots.length;
    expect(near > 0.45 && near < 0.5, `nearly half, and not ${near}`).toBe(true);
  });
});

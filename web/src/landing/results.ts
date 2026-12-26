/**
 * The results on the landing page, as HTML. Vite calls this while it builds the page, so the results are
 * there without any script. Every number comes from the file that the final test wrote.
 */
import { NUMBERS } from '../scene/ring.ts';
import { type Dot, SCALE, along, placeOf, saidOf, sentenceOf, typical } from './dots.ts';

/** A score, then the lowest and highest it may well be. */
type Ranged = readonly [value: number, low: number, high: number];
interface LensScore { miss: Ranged; even_miss: Ranged; wide_found: number; wide_wrongly: number }

/** `ml/results/page.json`, written by `ml/scripts/evaluate.py`. */
export interface Results {
  /** The checksum of the model that was tested. */
  model: string;
  counts: { lens_photos: number; lens_people: number; very_wide: number; stretch_photos: number; stretch_people: number };
  bytes: Record<string, number>;
  lens: Record<string, LensScore>;
  in_range: Ranged;
  stretch: Record<string, Ranged>;
  /** How often the checker warned about files that were widened by this much. */
  called_wider: Record<string, number>;
  dots: [noted: number, read: number, low: number, high: number][];
}

/** What another model once said, shown beside this one, would be untrue. So the build stops. */
export function ofModel<T extends { model: string }>(found: T, sha256: string, file: string): T {
  if (found.model !== sha256) throw new Error(`${file} comes from another model than contract/farwall.onnx. The README says what to run after an export.`);
  return found;
}

const TOOLS: Record<string, string> = { farwall: 'Farwall', litecalib: 'LiteCalib', geocalib: 'GeoCalib', always: 'Always 26 mm' };
/** Less than this much off is inside the pale band. */
const CLOSE = 1.25;

export const dotsOf = ({ dots }: Results): Dot[] => dots.map(([noted, lens, low, high]) => ({ noted, lens, low, high }));

const of100 = (share: number) => String(Math.round(share * 100));
const percent = (share: number) => `${of100(share)}%`;
const megabytes = (bytes: number) => `${Math.round(bytes / 1e6)} MB`;
const short = (value: number) => value.toFixed(2).replace(/\.?0+$/, '');

export function chartHtml(dots: readonly Dot[], picked: number): string {
  const { x, y, low, high } = placeOf(dots[picked]), edge = along(SCALE.from * CLOSE), rest = 100 - edge;
  const every = [...Array.from({ length: 28 }, (_, i) => SCALE.from + i), 40, 45, 50, 55, 60, 65, 70];
  const ruler = (name: string, box: string, mark: (at: number) => string) => {
    const marks = (list: readonly number[]) => list.map((mm) => mark(along(mm))).join('');
    return `<svg class="ruler ${name}" viewBox="${box}" preserveAspectRatio="none" aria-hidden="true"><path d="${marks(every)}"/><path class="long" d="${marks(NUMBERS)}"/></svg>`;
  };
  return `<figure class="chart">
        <div class="plot" data-plot>
          <svg class="band" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M0 100V${short(rest)}L${short(rest)} 0H100V${short(edge)}L${short(edge)} 100z"/></svg>
          ${ruler('ruler-x', '0 0 100 1', (at) => `M${short(at)} 0V1`)}
          ${ruler('ruler-y', '0 0 1 100', (at) => `M0 ${short(100 - at)}H1`)}
          <svg class="field" aria-hidden="true">
            <line class="exact" x1="0%" y1="100%" x2="100%" y2="0%"/>
            <text class="axis" x="0" y="0" dy="-1.01em">Read by Farwall, mm</text>
            <text class="axis end exactly" x="100%" y="0" dy="-1.01em">exactly right</text>
            <text class="axis end" x="100%" y="100%" dy="3.76em">Noted by the camera, mm</text>
            ${NUMBERS.map((mm) => `<text class="middle at-${mm}" x="${short(along(mm))}%" y="100%" dy="2.03em">${mm}</text><text class="end" x="0" y="${short(100 - along(mm))}%" dx="-1.01em" dy=".33em">${mm}</text>`).join('')}
            ${dots.map((dot) => `<circle cx="${placeOf(dot).x}" cy="${placeOf(dot).y}" r="4.5" data-dot="${[dot.noted, dot.lens, dot.low, dot.high].join(' ')}"/>`).join('')}
            <g class="picked" data-picked>
              <line class="drop" x1="${x}" y1="${y}" x2="${x}" y2="100%" data-down/><line class="drop" x1="0%" y1="${y}" x2="${x}" y2="${y}" data-side/>
              <line class="span" x1="${x}" y1="${low}" x2="${x}" y2="${high}" data-span/>
              <svg class="tip" x="${x}" y="${low}" data-low><path d="M-7 0H7"/></svg><svg class="tip" x="${x}" y="${high}" data-high><path d="M-7 0H7"/></svg>
              <circle cx="${x}" cy="${y}" r="7.5"/>
            </g>
          </svg>
          <input type="range" min="0" max="${dots.length - 1}" value="${picked}" autocomplete="off" aria-label="Go through the test photos, from the widest lens to the longest" aria-valuetext="${sentenceOf(dots[picked])}" hidden>
        </div>
      </figure>`;
}

interface Row {
  name: string;
  note: string;
  /** The number that decides which tool is best in this row. */
  score(tool: string): number | undefined;
  best: 'lowest' | 'highest';
  /** What stands in the cell, and a smaller line below it. */
  cell(tool: string): readonly [string, string?];
}

function rowsOf({ counts, bytes, lens, stretch }: Results): Row[] {
  const missed = (key: 'miss' | 'even_miss') => ({
    score: (tool: string) => Math.round(lens[tool][key][0] * 100),
    best: 'lowest' as const,
    cell: (tool: string) => { const [value, low, high] = lens[tool][key]; return [percent(value), `${of100(low)} to ${of100(high)}`] as const; },
  });
  return [
    { name: 'Typical miss of the lens', note: 'Half of the photos are closer than this.', ...missed('miss') },
    { name: 'The same, with every kind of lens counted equally', note: 'Nearly half of the photos were taken near 26 mm. Here they count no more than the very wide ones.', ...missed('even_miss') },
    {
      name: 'Very wide lenses found', note: `${counts.very_wide} of the ${counts.lens_photos} photos were taken at 20 mm or wider.`, best: 'highest',
      score: (tool) => lens[tool].wide_found, cell: (tool) => [`${lens[tool].wide_found} of ${counts.very_wide}`, `${lens[tool].wide_wrongly} wrongly`],
    },
    {
      name: 'Picks the stretched photo out of two', note: 'Times in 100. One of the two is a fifth wider. Guessing gets 50.', best: 'highest',
      score: (tool) => stretch[tool] && Math.round(stretch[tool][0] * 100),
      cell: (tool) => stretch[tool] ? [of100(stretch[tool][0]), `${of100(stretch[tool][1])} to ${of100(stretch[tool][2])}`] : tool === 'always' ? ['50'] : ['cannot tell'],
    },
    { name: 'To download', note: 'The model alone.', best: 'lowest', score: (tool) => bytes[tool], cell: (tool) => bytes[tool] ? [megabytes(bytes[tool])] : ['nothing'] },
  ];
}

export function tableHtml(results: Results): string {
  const tools = Object.keys(TOOLS).filter((tool) => results.lens[tool]);
  const body = rowsOf(results).map((row) => {
    // A rule of thumb that never looks at the photo does not compete.
    const scores = tools.filter((tool) => tool !== 'always').map(row.score).filter((score) => score !== undefined);
    const best = row.best === 'lowest' ? Math.min(...scores) : Math.max(...scores);
    const cells = tools.map((tool) => {
      const [value, more] = row.cell(tool), won = tool !== 'always' && row.score(tool) === best;
      return `<td role="cell" data-tool="${TOOLS[tool]}"${won ? ' class="best"' : ''}>${value}${more ? `<small>${more}</small>` : ''}</td>`;
    });
    return `<tr role="row"><th role="rowheader" scope="row">${row.name}<small>${row.note}</small></th>${cells.join('')}</tr>`;
  });
  return `<table class="versus" role="table">
          <caption class="unseen">Farwall and two free tools on the same photos</caption>
          <thead role="rowgroup"><tr role="row"><td role="cell"></td>${tools.map((tool) => `<th role="columnheader" scope="col">${TOOLS[tool]}</th>`).join('')}</tr></thead>
          <tbody role="rowgroup">${body.join('\n            ')}</tbody>
        </table>`;
}

export function resultsHtml(results: Results): string {
  const dots = dotsOf(results), first = typical(dots), { noted, read, range } = saidOf(dots[first]);
  const { counts, bytes, called_wider: warned, in_range: held } = results;
  const smaller = Math.floor(Math.min(...Object.entries(bytes).filter(([tool]) => tool !== 'farwall').map(([, size]) => size)) / bytes.farwall);
  return `<div class="test">
      <div class="words">
        <h2>Tested on rooms it never saw.</h2>
        <p>${counts.lens_photos} photos by ${counts.lens_people} people whose photos it did not learn from. Each dot is one of them. On the dashed line, Farwall read exactly the lens the camera had noted. In the pale band it was less than a quarter off.</p>
      </div>
      ${chartHtml(dots, first)}
      <div class="picked-words">
        <p class="said" data-said>The camera noted <b data-part="noted">${noted}</b>. Farwall read <b data-part="read">${read}</b>, most likely <span data-part="range">${range}</span>.</p>
        <p class="note" data-hint hidden><span class="by-mouse">Point at another dot, or press the arrow keys.</span><span class="by-finger">Slide a finger across the dots.</span></p>
      </div>
      <div class="dial"><div data-box="barrel"></div></div>
    </div>
    <div class="sheet">
      <div class="against">
        <div class="words">
          <h2>${smaller} times smaller, and it notices the stretch.</h2>
          <p>LiteCalib and GeoCalib are free tools from research, made to read a lens. They do that better than Farwall. But they are too large to load with a page, and neither can tell a stretched photo from an untouched one.</p>
        </div>
        ${tableHtml(results)}
      </div>
      <div class="honest">
        <div>
          <h3>When it warns</h3>
          <p>Of 100 photos made a fifth wider, the checker warns about ${of100(warned['1.2'])}. Of 100 untouched ones, it wrongly warns about ${of100(warned['1.0'])}. So a warning can be wrong, and a photo without one may still be stretched.</p>
        </div>
        <div>
          <h3>How sure it is</h3>
          <p>Every answer has a range, which should hold the true lens 80 times in 100. In this test it did so ${of100(held[0])} times.</p>
        </div>
        <div>
          <h3>What was not tested</h3>
          <p>Photos from booking sites. The test photos are openly licensed ones from Wikimedia Commons and Open Images, and the stretched ones were stretched for the test.</p>
        </div>
      </div>
      <details class="all">
        <summary>All ${counts.lens_photos} photos as a table</summary>
        <div class="scroll" tabindex="0" role="region" aria-label="All test photos">
          <table><thead><tr><th scope="col">Noted by the camera</th><th scope="col">Read by Farwall</th><th scope="col">Most likely</th></tr></thead>
          <tbody>${dots.map(saidOf).map((dot) => `<tr><td>${dot.noted}</td><td>${dot.read}</td><td>${dot.range}</td></tr>`).join('')}</tbody></table>
        </div>
      </details>
    </div>`;
}

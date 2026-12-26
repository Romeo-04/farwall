/** The chart of the final test, one dot for each photo. The build draws it, and the page lets a visitor pick a dot. */
import type { Reading } from '../scene/story.ts';

/** What the camera noted for a photo, and what was read from it. All in mm. */
export interface Dot extends Reading { noted: number }

/** Both axes run from here to there. Equal steps are equal ratios, as on the lens ring. */
export const SCALE = { from: 8, to: 72 };

/** How far along an axis a lens sits, in percent. */
export const along = (mm: number) => 100 * Math.log(mm / SCALE.from) / Math.log(SCALE.to / SCALE.from);

/** Where a photo is in the chart: across is the lens that was noted, up is the lens that was read. */
export function placeOf({ noted, lens, low, high }: Dot) {
  const at = (share: number) => `${share.toFixed(2).replace(/\.?0+$/, '')}%`;
  return { x: at(along(noted)), y: at(100 - along(lens)), low: at(100 - along(low)), high: at(100 - along(high)) };
}

/** Whole numbers, so the words match the marks on the lens. */
export const saidOf = ({ noted, lens, low, high }: Dot) =>
  ({ noted: `${Math.round(noted)} mm`, read: `${Math.round(lens)} mm`, range: `${Math.round(low)} to ${Math.round(high)}` });

export function sentenceOf(dot: Dot): string {
  const { noted, read, range } = saidOf(dot);
  return `The camera noted ${noted}. Farwall read ${read}, most likely ${range}.`;
}

/** The dot next to a point in a plot this many pixels wide and tall. None when the nearest is out of reach. */
export function nearest(dots: readonly Dot[], x: number, y: number, size: number, reach = 48): number | undefined {
  let best: number | undefined, least = reach;
  dots.forEach(({ noted, lens }, i) => {
    const far = Math.hypot((along(noted) / 100) * size - x, (1 - along(lens) / 100) * size - y);
    if (far < least) [best, least] = [i, far];
  });
  return best;
}

/** The photo in the middle when all are lined up from the closest answer to the worst. It is shown first. */
export function typical(dots: readonly Dot[]): number {
  const far = (i: number) => Math.abs(Math.log(dots[i].lens / dots[i].noted));
  return dots.map((_, i) => i).sort((a, b) => far(a) - far(b))[Math.floor((dots.length - 1) / 2)];
}

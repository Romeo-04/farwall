/** Where the photo hangs on the wall, and what the caliper's scale shows for it. Only sums. */
import { REACH, type Rule } from '../scene/caliper.ts';
import type { Box } from '../scene/story.ts';

/** The place of a photo of this shape in its area. `widest` is the widest shape it will take on, so that undoing a stretch moves one edge. */
export function hangIn(area: Box, shape: number, widest = shape): Box {
  const height = Math.min(area.height, area.width / widest);
  return { x: area.x + (area.width - height * widest) / 2, y: area.y + (area.height - height) / 2, width: height * shape, height };
}

/**
 * The scale for a photo this many caliper units wide, which can become `widest` units wide. 1.0 lies
 * where its right edge was when it was taken.
 */
export function ruleFor(units: number, stretch: number, widest = units): Rule {
  const trueWidth = units / stretch, twentieth = (value: number, round: (x: number) => number) => round(Number((value * 20).toFixed(6))) / 20;
  return {
    trueWidth, from: twentieth(Math.min(1, stretch) - 0.1, Math.floor), to: twentieth(Math.max(1, stretch) + 0.1, Math.ceil),
    end: widest + REACH.right + 12,
  };
}

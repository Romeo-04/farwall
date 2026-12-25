/** Reads the page's own layout: where each chapter starts, and the empty boxes the 3D fills. */
import { type Box, type Boxes, CHAPTERS, type Layout, type Reading } from '../scene/story.ts';

export interface Page {
  layout: Layout;
  /** Scroll positions where each chapter starts to stand still, and where it stops. */
  tops: number[];
  ends: number[];
}

export const chapterOf = (name: string) => document.getElementById(name)!;

export function measure(canvas: HTMLElement, reading: Reading): Page {
  const height = document.documentElement.clientHeight;
  const chapters = CHAPTERS.map((name) => {
    const boxes: Record<string, Box> = {};
    for (const place of chapterOf(name).querySelectorAll<HTMLElement>('[data-box]')) {
      // The boxes sit in fixed stages, so their place on the screen is their place in the story.
      const { x, y, width, height: tall } = place.getBoundingClientRect();
      if (width > 0 && tall > 0) boxes[place.dataset.box!] = { x, y, width, height: tall };
    }
    return boxes as Boxes;
  });
  const tops = CHAPTERS.map((name) => chapterOf(name).offsetTop);
  return {
    layout: { width: canvas.clientWidth, height: canvas.clientHeight, chapters, reading },
    tops,
    ends: tops.map((top, i) => Math.max(top + 1, top + chapterOf(CHAPTERS[i]).offsetHeight - height)),
  };
}

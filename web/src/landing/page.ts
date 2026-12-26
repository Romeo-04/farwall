/** Reads the page's own layout: where each chapter starts, and the empty boxes the 3D fills. */
import { type Box, type Boxes, CHAPTERS, type Layout, type Reading } from '../scene/story.ts';

export interface Page {
  layout: Layout;
  /** Where the lens of the results stands in the page. It scrolls with it. */
  dial: Box;
  /** Scroll positions where each chapter starts to stand still, and where it stops. */
  tops: number[];
  ends: number[];
}

export const chapterOf = (name: string) => document.getElementById(name)!;

function boxOf(place: Element): Box {
  const { x, y, width, height } = place.getBoundingClientRect();
  return { x, y, width, height };
}

export function measure(canvas: HTMLElement, reading: Reading): Page {
  const height = document.documentElement.clientHeight;
  const chapters = CHAPTERS.map((name) => {
    const boxes: Record<string, Box> = {};
    for (const place of chapterOf(name).querySelectorAll<HTMLElement>('.stage [data-box]')) {
      // These boxes sit in fixed stages, so their place on the screen is their place in the story.
      const box = boxOf(place);
      if (box.width > 0 && box.height > 0) boxes[place.dataset.box!] = box;
    }
    return boxes as Boxes;
  });
  const tops = CHAPTERS.map((name) => chapterOf(name).offsetTop);
  const dial = boxOf(chapterOf('proof').querySelector('[data-box]')!);
  return {
    layout: { width: canvas.clientWidth, height: canvas.clientHeight, chapters, reading },
    dial: { ...dial, y: dial.y + scrollY },
    tops,
    ends: tops.map((top, i) => Math.max(top + 1, top + chapterOf(CHAPTERS[i]).offsetHeight - height)),
  };
}

/** Picking a test photo in the chart, with the mouse, a finger or the arrow keys. */
import { type Reading, clamp, ease, mix } from '../scene/story.ts';
import { type Dot, along, nearest, placeOf, saidOf, sentenceOf } from './dots.ts';

export interface Chart {
  /** 0 = every dot is on the line, where a perfect answer would be. 1 = it is where Farwall read it. */
  land(progress: number): void;
}

/** `turned` hears about every photo that is picked, and about the first one right away. */
export function chartOn(root: HTMLElement, turned: (reading: Reading) => void): Chart {
  const find = <T extends Element>(what: string) => root.querySelector<T>(what)!;
  const plot = find<HTMLElement>('[data-plot]'), input = find<HTMLInputElement>('[data-plot] input'), picked = find<SVGGElement>('[data-picked]');
  const circles = [...root.querySelectorAll<SVGCircleElement>('[data-dot]')];
  const dots = circles.map(({ dataset }): Dot => {
    const [noted, lens, low, high] = dataset.dot!.split(' ').map(Number);
    return { noted, lens, low, high };
  });
  let landed = 1;

  const set = (what: string, places: Record<string, string>) => {
    for (const [name, value] of Object.entries(places)) find(`[data-picked] ${what}`).setAttribute(name, value);
  };
  const pick = (i: number) => {
    const { x, y, low, high } = placeOf(dots[i]);
    set('circle', { cx: x, cy: y });
    set('[data-down]', { x1: x, y1: y, x2: x });
    set('[data-side]', { y1: y, x2: x, y2: y });
    set('[data-span]', { x1: x, y1: low, x2: x, y2: high });
    set('[data-low]', { x, y: low });
    set('[data-high]', { x, y: high });
    for (const [name, words] of Object.entries(saidOf(dots[i]))) find(`[data-said] [data-part="${name}"]`).textContent = words;
    input.value = String(i);
    input.setAttribute('aria-valuetext', sentenceOf(dots[i]));
    turned(dots[i]);
  };

  const point = (event: PointerEvent) => {
    if (event.pointerType !== 'mouse' && event.buttons === 0) return;
    const { x, y, width } = plot.getBoundingClientRect();
    const i = nearest(dots, event.clientX - x, event.clientY - y, width, event.pointerType === 'mouse' ? 40 : 72);
    if (i !== undefined && String(i) !== input.value) pick(i);
  };
  plot.addEventListener('pointerdown', point);
  plot.addEventListener('pointermove', point);
  input.addEventListener('input', () => pick(Number(input.value)));
  input.hidden = find<HTMLElement>('[data-hint]').hidden = false;
  turned(dots[Number(input.value)]);

  return {
    land(progress) {
      if (progress === landed) return;
      landed = progress;
      circles.forEach((circle, i) => {
        // The widest lens goes first, the others follow.
        const moved = ease(progress * 1.6 - (i / Math.max(1, dots.length - 1)) * 0.6), { noted, lens } = dots[i];
        circle.setAttribute('cy', `${100 - mix(along(noted), along(lens), moved)}%`);
      });
      picked.style.opacity = String(clamp((progress - 0.9) * 10));
    },
  };
}

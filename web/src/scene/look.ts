/** The page's colours for the 3D. CSS owns them. three.js cannot read `oklch`, so a canvas turns them into plain ones. */
import type { Look } from './metal.ts';

export function readLook(from: Element = document.documentElement): Look {
  const styles = getComputedStyle(from), pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
  const color = (name: string) => {
    pen.fillStyle = styles.getPropertyValue(name).trim();
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b] = pen.getImageData(0, 0, 1, 1).data;
    return `#${[r, g, b].map((part) => part.toString(16).padStart(2, '0')).join('')}`;
  };
  return {
    paper: color('--paper'), ink: color('--ink'), plum: color('--plum'), marigold: color('--marigold'), sheet: color('--sheet'),
    font: styles.getPropertyValue('--font').split(',')[0].trim(),
  };
}

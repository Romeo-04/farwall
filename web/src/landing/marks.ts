/** Thin lines over the photo: how wide the pillows were, and which parts the model looks at again. */
import { naturalParts } from '../lib/look.ts';
import { PHONE_SHAPE, type Pose, clamp, ease, mix } from '../scene/story.ts';

/** Both front pillows, traced on the baked photo at 26 mm. Shares of its width and height, from the pillow's own middle. */
const PILLOWS = [
  { x: 0.4025, y: 0.7207, outline: 'M-.0665-.0574-.0365-.0597-.0075-.0560.0225-.0574.0865-.0614.0800-.0214.0745.0080.0795.0546.0445.0473.0005.0333-.0365.0486-.0855.0546-.0735.0146-.0665-.0214Z' },
  { x: 0.6005, y: 0.7207, outline: 'M-.0865-.0614-.0365-.0560.0135-.0574.0685-.0620.0665-.0294.0735.0106.0875.0546.0425.0486.0005.0333-.0405.0473-.0815.0560-.0765.0080-.0795-.0214Z' },
];

export interface Marks { draw(pose: Pose): void }

export function marksOver(svg: SVGSVGElement, guess: number): Marks {
  const add = <K extends 'path' | 'rect'>(kind: K, name: string) => {
    const shape = document.createElementNS('http://www.w3.org/2000/svg', kind);
    shape.setAttribute('class', name);
    shape.setAttribute('vector-effect', 'non-scaling-stroke');
    svg.append(shape);
    return shape;
  };
  const pillows = PILLOWS.map(({ outline }) => { const shape = add('path', 'pillow'); shape.setAttribute('d', outline); return shape; });
  const parts = naturalParts(guess), seen = parts.map(() => add('rect', 'seen')), casing = add('rect', 'casing'), looking = add('rect', 'looking');

  return {
    draw({ print, outline, looks, told }) {
      pillows.forEach((shape, i) => {
        const { x, y } = PILLOWS[i];
        shape.style.opacity = String(outline);
        // The height stays, so this is how wide the pillow was before the pull.
        shape.setAttribute('transform', `translate(${print.x + x * print.width} ${print.y + y * print.height}) scale(${print.height * PHONE_SHAPE} ${print.height})`);
      });
      const place = (shape: SVGRectElement, part: { x: number; y: number; width: number; height: number }, opacity: number) => {
        shape.style.opacity = String(opacity);
        if (opacity === 0) return;
        const inset = 3; // Keeps the line inside the photo when a part reaches its edge.
        shape.setAttribute('x', String(print.x + part.x * print.width + inset));
        shape.setAttribute('y', String(print.y + part.y * print.height + inset));
        shape.setAttribute('width', String(part.width * print.width - 2 * inset));
        shape.setAttribute('height', String(part.height * print.height - 2 * inset));
      };
      seen.forEach((shape, i) => place(shape, parts[i], 0.75 * clamp((looks - i - 0.6) / 0.4) * (1 - told)));
      // One bright frame glides from part to part, and rests on each.
      const now = clamp(looks - 0.5, 0, parts.length - 1), from = parts[Math.floor(now)], to = parts[Math.min(parts.length - 1, Math.floor(now) + 1)];
      const moved = ease((now % 1 - 0.25) / 0.5);
      const at = { x: mix(from.x, to.x, moved), y: mix(from.y, to.y, moved), width: mix(from.width, to.width, moved), height: mix(from.height, to.height, moved) };
      const bright = clamp(looks * 3) * clamp((parts.length - looks) * 3);
      place(casing, at, bright);
      place(looking, at, bright);
    },
  };
}

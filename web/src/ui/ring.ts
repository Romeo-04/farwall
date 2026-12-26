/**
 * Turning the lens ring by hand. A drag moves the ring under the finger, one to one, and it runs on a
 * little when let go. The hidden range input does the same for the keyboard and for screen readers,
 * and holds the limits.
 */
import { angleOf, lensAt } from '../scene/ring.ts';

export interface Hand {
  /** The barrel's radius on the screen, in pixels. */
  radius(): number;
  /** Without motion the ring stops where it is let go. */
  calm(): boolean;
  /** What a screen reader says about a lens. */
  words(lens: number): string;
  turned(lens: number): void;
}

export interface Ring {
  /** Tells the ring which lens is set now. */
  set(lens: number): void;
  /** The widest and the longest lens it turns to, in whole mm. */
  limit(widest: number, longest: number): void;
}

export function ringOf(box: HTMLElement, { radius, calm, words, turned }: Hand): Ring {
  const input = box.querySelector('input')!;
  let lens = Number(input.value), held = -1, from = { x: 0, angle: 0 }, speed = 0, last = { x: 0, time: 0 }, running = 0;

  const say = () => {
    input.value = String(Math.round(lens));
    input.setAttribute('aria-valuetext', words(lens));
  };
  const turn = (angle: number) => {
    lens = lensAt(angle, Number(input.min), Number(input.max));
    say();
    turned(lens);
  };

  box.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || (held >= 0 && !event.isPrimary)) return; // A second finger. A new first one takes over.
    cancelAnimationFrame(running);
    held = event.pointerId;
    box.setPointerCapture(held);
    from = { x: event.clientX, angle: angleOf(lens) };
    last = { x: event.clientX, time: event.timeStamp };
    speed = 0;
    turned(lens); // A hand on the ring ends any move that the page makes with it.
  });
  box.addEventListener('pointermove', (event) => {
    if (event.pointerId !== held) return;
    const time = Math.max(1, event.timeStamp - last.time);
    speed = speed * 0.6 + (-(event.clientX - last.x) / radius() / time) * 0.4;
    last = { x: event.clientX, time: event.timeStamp };
    turn(from.angle - (event.clientX - from.x) / radius());
  });
  const release = (event: PointerEvent) => {
    if (event.pointerId !== held) return;
    held = -1;
    if (calm() || event.type === 'pointercancel' || event.timeStamp - last.time > 60) return;
    let before = performance.now();
    const run = (stamp: number) => {
      const step = Math.min(40, stamp - before);
      before = stamp;
      speed *= Math.exp(-step / 180);
      turn(angleOf(lens) + speed * step);
      if (Math.abs(speed) > 0.00005) running = requestAnimationFrame(run);
    };
    running = requestAnimationFrame(run);
  };
  box.addEventListener('pointerup', release);
  box.addEventListener('pointercancel', release);
  input.addEventListener('input', () => {
    cancelAnimationFrame(running);
    lens = Number(input.value);
    say();
    turned(lens);
  });
  say();
  return {
    set(value) {
      cancelAnimationFrame(running);
      lens = value;
      say();
    },
    limit(widest, longest) {
      input.min = String(widest);
      input.max = String(longest);
    },
  };
}

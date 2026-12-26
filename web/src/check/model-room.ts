/**
 * The same photo, two rooms: a short one behind the lens that was read, and a deeper one behind a normal
 * lens. Going from one to the other never changes the small photo on the phone.
 */
import { NORMAL_LENS_MM, depthFactor } from '../lib/geometry.ts';
import type { Reading } from '../lib/reading.ts';
import { readLook } from '../scene/look.ts';
import type { Miniature } from '../scene/miniature.ts';
import { clamp } from '../scene/story.ts';
import { Glide } from '../ui/glide.ts';

/** Nearer to a normal lens than this, both rooms look alike and there is nothing to show. */
const ALIKE = 0.08;

export class ModelRoom {
  private readonly canvas: HTMLCanvasElement;
  private readonly tag: HTMLElement;
  private readonly words: HTMLElement;
  private readonly choices: HTMLInputElement[];
  private miniature: Miniature | undefined;
  private lens = NORMAL_LENS_MM;
  /** From 0, as it was taken, to 1, as it looks. */
  private readonly looks = new Glide(0, 0.0055, 0.001);
  private running = false;
  private before = 0;
  private played = false;
  private soon = 0;

  constructor(private readonly root: HTMLElement, private readonly calm: MediaQueryList) {
    this.canvas = root.querySelector('canvas')!;
    this.tag = root.querySelector('.tag')!;
    this.words = root.querySelector('[data-model-words]')!;
    this.choices = [...root.querySelectorAll('input')];
    for (const choice of this.choices) choice.addEventListener('change', () => { this.played = true; this.go(choice.value === 'looks'); });
    new ResizeObserver(() => { this.fit(); this.wake(); }).observe(this.canvas);
    // Once, when it comes into view, the room shows what it is about.
    new IntersectionObserver(([seen]) => {
      if (seen.intersectionRatio < 0.9 || this.played || this.root.hidden || !this.miniature || calm.matches) return;
      this.played = true;
      this.soon = window.setTimeout(() => this.go(true), 500);
    }, { threshold: [0, 0.9] }).observe(this.canvas);
  }

  async open(folder: string) {
    if (this.miniature) return;
    try {
      const { Miniature } = await import('../scene/miniature.ts');
      this.miniature = await Miniature.open(this.canvas, readLook(), folder);
      this.canvas.addEventListener('webglcontextlost', () => { this.miniature = undefined; this.root.hidden = true; });
      this.fit();
      this.start();
    } catch (reason) {
      console.warn('The model room stays away without 3D.', reason);
    }
  }

  /** Sets the room up for the lens that was read, in the whole mm that are on the screen. */
  show({ lens, doubt }: Reading) {
    this.lens = doubt ? NORMAL_LENS_MM : Math.round(lens.value);
    this.start();
  }

  private start() {
    clearTimeout(this.soon);
    this.root.hidden = !this.miniature || Math.abs(depthFactor(this.lens) - 1) < ALIKE;
    this.played = false;
    this.looks.jump(0);
    this.choose(false);
    this.wake();
  }

  private go(looks: boolean) {
    clearTimeout(this.soon); // Whoever chose first keeps their choice.
    this.choose(looks);
    this.looks.goal = looks ? 1 : 0;
    this.wake();
  }

  private choose(looks: boolean) {
    for (const choice of this.choices) choice.checked = (choice.value === 'looks') === looks;
    const times = depthFactor(this.lens);
    this.words.textContent = looks
      ? `Read as a normal phone photo, the same picture needs a room ${times.toFixed(1)} times as deep, with a bed ${times.toFixed(1)} times as long. The photo on the little phone stays the same.`
      : `A ${this.lens} mm lens took it, in a room of ordinary depth. This is Farwall's own model room, not yours.`;
  }

  private fit() {
    const { width, height } = this.canvas.getBoundingClientRect();
    if (width > 0) this.miniature?.resize(width, height, Math.min(devicePixelRatio, 2));
  }

  private wake() {
    if (this.running) return;
    this.running = true;
    this.before = performance.now();
    requestAnimationFrame(this.step);
  }

  private readonly step = (stamp: number) => {
    const ms = clamp(stamp - this.before, 0, 50);
    this.before = stamp;
    if (this.calm.matches) this.looks.jump();
    this.running = this.looks.step(ms);
    this.draw();
    if (this.running) requestAnimationFrame(this.step);
  };

  private draw() {
    if (!this.miniature || this.root.hidden) return;
    const depth = depthFactor(this.lens) ** this.looks.at, { x, y } = this.miniature.draw(depth, this.lens * depth);
    this.tag.textContent = `${depth.toFixed(1)}x`;
    this.tag.style.translate = `calc(${x}px - 50%) calc(${y}px - 50%)`;
  }
}

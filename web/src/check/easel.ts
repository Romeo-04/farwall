/**
 * The visitor's photo on the wall. It shows which part the model looks at, and once there is an answer
 * the tools come: the lens ring turned to it, and the caliper closed on the photo.
 */
import type { Part } from '../lib/look.ts';
import type { Reading } from '../lib/reading.ts';
import { zoomWords } from '../lib/words.ts';
import type { Bench } from '../scene/bench.ts';
import { readLook } from '../scene/look.ts';
import { type Box, NORMAL, clamp, mixRatio } from '../scene/story.ts';
import { Glide } from '../ui/glide.ts';
import { type Ring, ringOf } from '../ui/ring.ts';
import { hangIn, ruleFor } from './place.ts';

/** The last number on the ring. */
const LONGEST = 70;
/** Zoomed in further than this, most photos are only blocks. */
const MOST_ZOOM = 4;
/** The height of the caliper's numbers on the screen, in pixels. */
const SMALLEST_NUMBERS = 8.5;

export class Easel {
  private readonly place: HTMLElement;
  private readonly print: HTMLElement;
  private readonly photo: HTMLImageElement;
  private readonly frame: HTMLElement;
  private readonly canvas: HTMLCanvasElement;
  private readonly strip: HTMLElement;
  private readonly lens: HTMLElement;
  private readonly undoing: HTMLButtonElement;
  private readonly ring: Ring;

  private bench: Bench | undefined;
  private reading: Reading | undefined;
  private fileShape = 4 / 3;
  private undone = false;
  private area: Box = { x: 0, y: 0, width: 1, height: 1 };
  private barrel: Box = this.area;
  private unit = 1;

  private readonly x = new Glide(0);
  private readonly y = new Glide(0);
  private readonly width = new Glide(1);
  private readonly height = new Glide(1);
  /** How many times larger the middle of the photo is shown. */
  private readonly zoom = new Glide(1, 0.012, 0.001);
  private readonly turned = new Glide(Math.log(NORMAL), 0.007, 0.0005);
  /** From 0, not here, to 1: the marks of the range, the barrel, the caliper. */
  private readonly sure = new Glide(0, 0.009, 0.002);
  private readonly up = new Glide(0, 0.009, 0.002);
  private readonly held = new Glide(0, 0.0075, 0.001);
  private running = false;
  private before = 0;

  constructor(private readonly wall: HTMLElement, private readonly calm: MediaQueryList) {
    const find = <T extends HTMLElement>(what: string) => wall.querySelector<T>(what)!;
    this.place = find('.place');
    this.print = find('.print');
    this.photo = find('.print img');
    this.frame = find('.looking');
    this.canvas = find('canvas');
    this.strip = find('.strip');
    this.lens = find('.lens');
    this.undoing = find('[data-undo]');
    this.ring = ringOf(this.lens, {
      radius: () => this.barrel.width / 2,
      calm: () => calm.matches,
      words: (lens) => `${Math.round(lens)} mm. ${this.wordsFor(lens)}`,
      turned: (lens) => this.turn(lens),
    });
    this.undoing.addEventListener('click', () => this.undo(!this.undone));
    new ResizeObserver(() => this.fit()).observe(wall);
  }

  /** Gets the 3D tools. Without them the ring is a plain slider, and the numbers tell the rest. */
  async open() {
    try {
      const { Bench } = await import('../scene/bench.ts');
      this.bench = await Bench.open(this.canvas, readLook());
      this.canvas.addEventListener('webglcontextlost', () => this.bare());
      this.fit();
      this.wall.classList.remove('bare');
      if (this.reading) this.bring(this.reading);
    } catch (reason) {
      console.warn('The checker goes on without 3D.', reason);
      this.bare();
    }
  }

  private bare() {
    this.bench = undefined;
    this.wall.classList.add('bare');
    if (this.reading) this.say(Math.exp(this.turned.at));
  }

  /** Hangs another photo. The tools leave, because they told about the last one. */
  hang(address: string, width: number, height: number) {
    if (this.photo.src.startsWith('blob:') && this.photo.src !== address) URL.revokeObjectURL(this.photo.src);
    this.photo.src = address;
    this.fileShape = width / height;
    this.reading = undefined;
    this.undone = false;
    this.strip.inert = true;
    this.strip.classList.remove('told');
    this.zoom.jump(1);
    for (const tool of [this.sure, this.up, this.held]) tool.goal = 0;
    this.fit();
  }

  /** Shows which part of the photo the model looks at now. */
  look({ x, y, width, height }: Part) {
    const share = (part: number) => `${part * 100}%`;
    Object.assign(this.frame.style, { left: share(x), top: share(y), width: share(width), height: share(height) });
    this.frame.classList.add('on');
  }

  answer(reading: Reading) {
    this.frame.classList.remove('on');
    if (reading.doubt) return; // The tools would look surer than the reading is.
    this.reading = reading;
    const widest = Math.round(reading.lens.value);
    this.ring.limit(widest, Math.max(widest + 1, Math.min(LONGEST, widest * MOST_ZOOM)));
    this.ring.set(widest);
    this.say(widest);
    this.undoing.hidden = reading.verdict === 'natural';
    this.undoing.textContent = 'Undo the stretch';
    this.strip.inert = false;
    this.strip.classList.add('told');
    this.fit(false);
    if (this.bench) this.bring(reading);
  }

  /** The tools come in: the ring turns from a normal lens to the answer, then the caliper closes on the photo. */
  private bring(reading: Reading) {
    this.engrave();
    this.turned.jump(Math.log(NORMAL));
    this.turned.goal = Math.log(reading.lens.value);
    this.up.goal = this.sure.goal = this.held.goal = 1;
    this.wake();
  }

  private undo(on: boolean) {
    this.undone = on;
    this.undoing.textContent = on ? 'Show it as sent' : 'Undo the stretch';
    this.aim();
    this.wake();
  }

  /** The visitor turns the ring. At its stop it is back at the reading. */
  private turn(lens: number) {
    if (!this.reading) return;
    const read = this.reading.lens.value, home = lens <= Math.round(read) + 0.01;
    const to = Math.log(home ? read : lens);
    if (this.turned.at === this.turned.goal) this.turned.jump(to); // One to one with the finger.
    else this.turned.goal = to; // Still coming in: it catches up without a jump.
    this.zoom.jump(home ? 1 : Math.max(1, lens / read));
    this.sure.goal = home ? 1 : 0;
    this.say(home ? Math.round(read) : lens);
    this.wake();
  }

  private wordsFor(lens: number): string {
    const mm = Math.round(lens), how = this.wall.classList.contains('bare') ? 'Move the slider' : 'Turn the ring';
    return !this.reading || mm <= Math.round(this.reading.lens.value) ? `This photo's lens. ${how} for a longer one.` : zoomWords(mm);
  }

  private say(lens: number) {
    this.strip.querySelector('[data-ring-lens]')!.textContent = `${Math.round(lens)} mm`;
    this.strip.querySelector('[data-ring-words]')!.textContent = this.wordsFor(lens);
  }

  /** Reads the page's layout: CSS decides where the photo and the barrel may be. */
  private fit(jump = true) {
    const wall = this.wall.getBoundingClientRect(), inWall = (element: Element): Box => {
      const { x, y, width, height } = element.getBoundingClientRect();
      return { x: x - wall.x, y: y - wall.y, width, height };
    };
    this.area = inWall(this.place);
    if (this.area.width < 1) return; // The wall shows no photo now.
    this.barrel = inWall(this.lens);
    this.unit = Number(getComputedStyle(this.wall).getPropertyValue('--unit'));
    this.bench?.resize(wall.width, wall.height, Math.min(devicePixelRatio, 2));
    this.aim();
    if (jump) for (const side of [this.x, this.y, this.width, this.height]) side.jump();
    if (this.reading) this.engrave();
    this.wake();
  }

  /** The widest shape the photo takes on: undoing a stretch can make it wider. */
  private get widest() {
    return this.reading && this.reading.verdict !== 'natural' ? Math.max(this.fileShape, this.reading.trueShape.value) : this.fileShape;
  }

  private aim() {
    const box = hangIn(this.area, this.undone ? this.reading!.trueShape.value : this.fileShape, this.widest);
    this.x.goal = box.x;
    this.y.goal = box.y;
    this.width.goal = box.width;
    this.height.goal = box.height;
  }

  /** The caliper's scale depends on the photo and on the size it has here. */
  private engrave() {
    const tall = this.height.goal / this.unit;
    this.bench?.rule(ruleFor(tall * this.fileShape, this.reading!.stretch.value, tall * this.widest), Math.max(10.5, SMALLEST_NUMBERS / this.unit));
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
    let moving = false;
    for (const part of [this.x, this.y, this.width, this.height, this.zoom, this.turned, this.sure, this.up, this.held]) {
      if (this.calm.matches) part.jump();
      else moving = part.step(ms) || moving;
    }
    this.show();
    this.running = moving;
    if (moving) requestAnimationFrame(this.step);
  };

  private show() {
    const print: Box = { x: this.x.at, y: this.y.at, width: this.width.at, height: this.height.at }, border = Math.max(6, print.height * 0.028);
    Object.assign(this.print.style, {
      translate: `${print.x - border}px ${print.y - border}px`, padding: `${border}px`,
      width: `${print.width + 2 * border}px`, height: `${print.height + 2 * border}px`,
    });
    this.photo.style.scale = String(this.zoom.at);
    if (!this.bench) return;
    const ring = Math.exp(this.turned.at), { low, high } = this.reading?.lens ?? { low: ring, high: ring }, { barrel } = this;
    this.bench.draw({
      print, border, ring, caliper: this.held.at,
      barrel: { ...barrel, y: barrel.y + (1 - this.up.at) * (barrel.height + 60) },
      range: [mixRatio(ring, low, this.sure.at), mixRatio(ring, high, this.sure.at)],
    }, this.unit);
  }
}

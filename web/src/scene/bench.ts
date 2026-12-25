/** The tools over the visitor's own photo: a see-through screen that lies on the wall, in the wall's pixels. */
import { WebGLRenderer } from 'three';
import type { Rule } from './caliper.ts';
import { fitPage, pageCamera } from './flat.ts';
import type { Look } from './metal.ts';
import { type Hands, Tools } from './tools.ts';

/** A visitor's photo can come from any lens, so this ring goes further than the one on the landing page. */
const ENGRAVED = [10, 13, 16, 20, 26, 35, 50, 70];

export class Bench {
  private readonly renderer: WebGLRenderer;
  private readonly tools: Tools;
  private readonly page = pageCamera();

  private constructor(canvas: HTMLCanvasElement, look: Look) {
    this.renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
    this.renderer.autoClear = false;
    this.renderer.setClearColor('#000000', 0);
    this.tools = new Tools(this.renderer, look, ENGRAVED);
  }

  static async open(canvas: HTMLCanvasElement, look: Look): Promise<Bench> {
    await document.fonts.load(`640 20px ${look.font}`); // The numbers on the ring are painted with it.
    const bench = new Bench(canvas, look);
    await bench.tools.warmUp(bench.page);
    return bench;
  }

  resize(width: number, height: number, density: number) {
    this.renderer.setPixelRatio(density);
    this.renderer.setSize(width, height, false);
    fitPage(this.page, width, height);
    this.tools.resize(width);
  }

  /** Gives the caliper the scale for one photo, with numbers of this height in its own units. */
  rule(rule: Rule, numbers: number) { this.tools.rule(rule, numbers); }

  /** `unit` is how many pixels one unit of the caliper takes. */
  draw(hands: Hands, unit: number) {
    this.renderer.clear();
    this.tools.draw(this.page, hands, unit);
  }
}

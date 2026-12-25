/** The lens barrel and the caliper with their shadows, drawn over what is on the screen already. */
import { type OrthographicCamera, Scene, type WebGLRenderer } from 'three';
import { Caliper, type Rule } from './caliper.ts';
import { Shade, grow } from './flat.ts';
import { type Engraved, LensBarrel } from './lens.ts';
import { type Look, lamp, metals, reflections } from './metal.ts';
import type { Pose } from './story.ts';

export type Hands = Pick<Pose, 'print' | 'border' | 'barrel' | 'ring' | 'range' | 'caliper'>;

export class Tools {
  private readonly barrel: LensBarrel;
  private readonly caliper: Caliper;
  private readonly shades = new Scene();
  private readonly things = new Scene();
  private readonly lamp = lamp();
  private readonly barrelShade = new Shade('#1B1024', 0.44);
  private readonly caliperShade = new Shade('#1B1024', 0.4);

  constructor(private readonly renderer: WebGLRenderer, look: Look, lenses?: Engraved) {
    const made = metals(look, reflections(renderer, look));
    this.barrel = new LensBarrel(made, look, lenses);
    this.caliper = new Caliper(made, look);
    this.shades.add(this.barrelShade.mesh, this.caliperShade.mesh);
    this.things.add(this.barrel.group, this.caliper.group, this.lamp);
  }

  resize(width: number) { this.lamp.position.set(width * 0.66, 60, 900); }

  /** Gives the caliper another scale. */
  rule(rule: Rule, numbers?: number) { this.caliper.rule(rule, numbers); }

  /** `unit` is how many pixels one unit of the caliper takes. */
  draw(page: OrthographicCamera, { print, border, barrel, ring, range, caliper }: Hands, unit: number) {
    const { renderer } = this, outer = grow(print, border), wide = barrel.width;
    this.barrel.fit(barrel);
    this.barrel.turn(ring);
    this.barrel.span(ring, ...range);
    // The rim is round, so its shadow starts well below the top.
    const rim = barrel.y + barrel.height - wide * LensBarrel.height;
    this.barrelShade.under({ x: barrel.x + wide * 0.06, y: rim + wide * 0.14, width: wide * 0.88, height: wide }, wide * 0.075, 0, 1);
    const { raised, beam } = this.caliper.hold(outer, border, caliper, unit);
    this.caliperShade.under({ ...beam, y: beam.y - raised }, 9, 9, caliper);
    renderer.render(this.shades, page);
    renderer.clearDepth();
    renderer.render(this.things, page);
  }

  warmUp(page: OrthographicCamera) { return this.renderer.compileAsync(this.things, page); }
}

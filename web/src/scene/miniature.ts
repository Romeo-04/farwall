/** The small model beside a reading: the film set, open, with the phone that takes the photo. */
import { Color, WebGLRenderer } from 'three';
import type { Look } from './metal.ts';
import { FilmSet } from './set.ts';
import { modelOf } from './story.ts';
import { Studio } from './studio.ts';

export class Miniature {
  private readonly renderer: WebGLRenderer;
  private readonly studio: Studio;
  private readonly paper: Color;
  private readonly size = { width: 1, height: 1 };

  private constructor(canvas: HTMLCanvasElement, set: FilmSet, look: Look) {
    this.renderer = new WebGLRenderer({ canvas, antialias: true });
    this.renderer.autoClear = false;
    this.paper = new Color(look.paper);
    this.studio = new Studio(this.renderer, set);
  }

  static async open(canvas: HTMLCanvasElement, look: Look, folder: string): Promise<Miniature> {
    const miniature = new Miniature(canvas, await FilmSet.load(folder, look.ink), look);
    await miniature.studio.warmUp(modelOf(1, 26, { width: 300, height: 200 }), 300, 200);
    return miniature;
  }

  resize(width: number, height: number, density: number) {
    Object.assign(this.size, { width, height });
    this.renderer.setPixelRatio(density);
    this.renderer.setSize(width, height, false);
  }

  /** Draws the set `depth` times as deep, with this lens on the phone. Returns where the middle of its measuring line is. */
  draw(depth: number, lens: number): { x: number; y: number } {
    const { renderer, studio, size } = this, pose = modelOf(depth, lens, size);
    studio.arrange(pose);
    renderer.setViewport(0, 0, size.width, size.height);
    renderer.setClearColor(this.paper);
    renderer.clear();
    studio.draw(pose, size.width, size.height);
    return studio.spotOfRoom(pose, size);
  }
}

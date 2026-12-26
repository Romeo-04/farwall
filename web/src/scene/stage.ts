/**
 * The landing page's screen, one pose at a time: the film set, the photo the phone takes of it, and the
 * tools in front. The screen is measured in pixels from its top left corner, the set in metres.
 */
import { Color, Mesh, MeshBasicMaterial, PlaneGeometry, SRGBColorSpace, Scene, TextureLoader, WebGLRenderer } from 'three';
import { Card } from './card.ts';
import { Shade, fitPage, grow, pageCamera, place } from './flat.ts';
import type { Look } from './metal.ts';
import type { FilmSet } from './set.ts';
import type { Pose } from './story.ts';
import { Studio } from './studio.ts';
import { Tools } from './tools.ts';

/** The caliper is built for a photo this many units tall. */
const CALIPER_UNITS = 300;
/** Photo paper. */
const PAPER = '#FDFCFE';

export class Stage {
  private readonly renderer: WebGLRenderer;
  private readonly studio: Studio;
  private readonly tools: Tools;
  private readonly page = pageCamera();
  private readonly table = new Scene();
  private readonly veil: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly border: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly shade = new Shade('#2A1836', 0.34);
  private readonly card = new Card(PAPER);
  private readonly paper: Color;
  private readonly size = { width: 1, height: 1 };

  constructor(canvas: HTMLCanvasElement, set: FilmSet, look: Look) {
    this.renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.autoClear = false;
    this.paper = new Color(look.paper);
    this.studio = new Studio(this.renderer, set);
    this.tools = new Tools(this.renderer, look);
    const flat = (color: string, order: number) => {
      const quad = new Mesh(new PlaneGeometry(1, 1), new MeshBasicMaterial({ color, transparent: true, depthTest: false, depthWrite: false, toneMapped: false }));
      quad.renderOrder = order;
      quad.frustumCulled = false;
      this.table.add(quad);
      return quad;
    };
    this.veil = flat(look.paper, 0);
    this.shade.mesh.renderOrder = 1;
    this.table.add(this.shade.mesh);
    this.border = flat(PAPER, 2);
    this.table.add(this.card.group);
  }

  resize(width: number, height: number, density: number) {
    Object.assign(this.size, { width, height });
    this.renderer.setPixelRatio(density);
    this.renderer.setSize(width, height, false);
    fitPage(this.page, width, height);
    this.tools.resize(width);
  }

  draw(pose: Pose) {
    const { renderer, studio, card, size: { width, height } } = this, { print, border, turned } = pose;
    const shown = print.y < height && print.y + print.height > 0, turning = shown && turned > 0;
    studio.arrange(pose);
    if (turning && turned < 0.5) studio.develop(pose, card.front);

    renderer.setViewport(0, 0, width, height);
    renderer.setClearColor(this.paper);
    renderer.clear();
    if (pose.studio > 0.001) studio.draw(pose, width, height);

    place(this.veil, { x: 0, y: 0, width, height });
    this.veil.material.opacity = 1 - pose.studio;
    this.veil.visible = pose.studio < 0.999 && pose.studio > 0.001;
    const outer = grow(print, border), covered = turning ? card.turn(outer, print, turned) : outer;
    this.shade.mesh.visible = shown && border > 0.3;
    this.border.visible = this.shade.mesh.visible && !turning;
    card.group.visible = turning;
    place(this.border, outer);
    if (this.shade.mesh.visible) this.shade.under(covered, 10 + outer.height * 0.05, outer.height * 0.045, Math.min(1, border / 6));
    renderer.clearDepth();
    renderer.render(this.table, this.page);

    if (shown && !turning) studio.drawPhoto(pose, width, height);
    this.tools.draw(this.page, pose, print.height / CALIPER_UNITS);
  }

  /** The middle of each measuring line on the screen, for the labels. Call after `draw`. */
  spotOfRoom(pose: Pose) { return this.studio.spotOfRoom(pose, this.size); }
  spotOfBed(pose: Pose) { return this.studio.spotOfBed(pose, this.size); }

  sharpen(folder: string) { return this.studio.sharpen(folder); }

  /** Puts a real photo on the back of the one that the phone took. */
  async back(address: string) {
    const photo = await new TextureLoader().loadAsync(address);
    Object.assign(photo, { colorSpace: SRGBColorSpace, anisotropy: 8 });
    this.renderer.initTexture(photo);
    this.card.back = photo;
  }

  async warmUp(pose: Pose) {
    await this.studio.warmUp(pose, this.size.width, this.size.height);
    await this.renderer.compileAsync(this.table, this.page);
    await this.tools.warmUp(this.page);
  }

  dispose() { this.card.dispose(); this.studio.dispose(); this.renderer.dispose(); }
}

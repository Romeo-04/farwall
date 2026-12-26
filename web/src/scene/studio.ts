/** The film set as the studio camera sees it, and the photo that the phone standing in it takes. */
import { Color, HalfFloatType, PerspectiveCamera, Vector3, type WebGLRenderer, WebGLRenderTarget } from 'three';
import { viewFromLens } from '../lib/geometry.ts';
import { BED, type FilmSet, ROOM_LINE } from './set.ts';
import { type Box, EYE, PHONE_SHAPE, type Point, type Pose, ROOM } from './story.ts';

/** What the window of the room looks out on. */
const SKY = '#F6F1F8';
const NEAR = 0.02, FAR = 90;

export class Studio {
  private readonly eye = new PerspectiveCamera();
  private readonly crew = new PerspectiveCamera();
  private readonly small = new WebGLRenderTarget(320, 240, { type: HalfFloatType, samples: 4 });
  private readonly sky = new Color(SKY);

  constructor(private readonly renderer: WebGLRenderer, private readonly set: FilmSet) { set.screen.material.map = this.small.texture; }

  /** Puts the set in place, and the live photo on the phone's small screen when the set can be seen. */
  arrange(pose: Pose) {
    this.set.arrange(pose);
    if (pose.studio > 0.001) this.shoot(pose, PHONE_SHAPE, () => this.renderer.setRenderTarget(this.small));
    this.renderer.setRenderTarget(null);
  }

  /** The whole set, on a screen of this size. Call `arrange` first. */
  draw(pose: Pose, width: number, height: number) {
    this.aim(pose, width, height);
    this.renderer.render(this.set.scene, this.crew);
  }

  /** The photo itself, in its place on a screen of this height. Call `arrange` first. */
  drawPhoto(pose: Pose, width: number, height: number) {
    const { renderer } = this, { print } = pose, box = [print.x, height - print.y - print.height, print.width, print.height] as const;
    this.shoot(pose, pose.shape, () => {
      renderer.setViewport(...box);
      renderer.setScissor(...box);
      renderer.setScissorTest(true);
    });
    renderer.setScissorTest(false);
    renderer.setViewport(0, 0, width, height);
  }

  /** The photo as a picture of its own. Call `arrange` first. */
  develop(pose: Pose, onto: WebGLRenderTarget) {
    // Sizes go in steps, because new memory for every small change would make the move stutter.
    const width = 128 * Math.ceil(Math.min(1536, pose.print.width * this.renderer.getPixelRatio()) / 128);
    if (width > onto.width || width < onto.width / 2) onto.setSize(width, Math.round(width / pose.shape));
    this.shoot(pose, pose.shape, () => this.renderer.setRenderTarget(onto));
    this.renderer.setRenderTarget(null);
  }

  /** The middle of each measuring line on the screen, for the labels. Call after `draw`. */
  spotOfRoom(pose: Pose, screen: Pick<Box, 'width' | 'height'>) { return this.whereIs([ROOM_LINE.x, ROOM_LINE.y, (-ROOM.depth * pose.depth) / 2], screen); }
  spotOfBed(pose: Pose, screen: Pick<Box, 'width' | 'height'>) { return this.whereIs([BED.side, BED.top, (-(BED.near + BED.head) * pose.depth) / 2], screen); }

  private whereIs(point: Point, { width, height }: Pick<Box, 'width' | 'height'>): { x: number; y: number } {
    const spot = new Vector3(...point).project(this.crew);
    return { x: ((spot.x + 1) / 2) * width, y: ((1 - spot.y) / 2) * height };
  }

  /** What the phone sees through this lens. */
  private shoot(pose: Pose, shape: number, onto: () => void) {
    const { renderer, set, eye } = this, back = set.asThePhoneSeesIt(pose), { tanX, tanY } = viewFromLens(pose.lens, shape);
    eye.position.set(0, EYE, 0);
    eye.projectionMatrix.makePerspective(-NEAR * tanX, NEAR * tanX, NEAR * tanY, -NEAR * tanY, NEAR, FAR);
    eye.projectionMatrixInverse.copy(eye.projectionMatrix).invert();
    onto();
    renderer.setClearColor(this.sky);
    renderer.clear();
    renderer.render(set.scene, eye);
    back();
  }

  /** The studio camera. A 36 x 24 picture fills the set's box, and the view goes on past its edges. */
  private aim({ shot, set }: Pose, screenWidth: number, screenHeight: number) {
    const width = Math.min(set.width, set.height * 1.5), height = width / 1.5;
    const x = set.x + (set.width - width) / 2, y = set.y + (set.height - height) / 2;
    Object.assign(this.crew, { fov: (360 / Math.PI) * Math.atan(12 / shot.focal), near: 0.5, far: 80 });
    this.crew.setViewOffset(width, height, -x, -y, screenWidth, screenHeight);
    this.crew.position.set(...shot.from);
    this.crew.lookAt(...shot.to);
    this.crew.updateMatrixWorld();
  }

  /** Swaps in the large pictures. */
  sharpen(folder: string) { return this.set.sharpen(folder); }

  /** Gets every shape and picture ready, so the first move does not stutter. */
  warmUp(pose: Pose, width: number, height: number) {
    this.set.arrange({ ...pose, opened: 1, roomLine: 1, bedLine: 1 });
    this.aim(pose, width, height);
    return this.renderer.compileAsync(this.set.scene, this.crew);
  }

  dispose() { this.small.dispose(); }
}

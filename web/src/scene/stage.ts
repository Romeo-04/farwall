/**
 * Draws one pose: the film set, the photo the phone takes of it, and the tools in front.
 * The screen is measured in pixels from its top left corner, the set in metres.
 */
import {
  Color, HalfFloatType, Mesh, MeshBasicMaterial, OrthographicCamera, PerspectiveCamera, PlaneGeometry, Scene, ShaderMaterial,
  Vector2, Vector3, WebGLRenderer, WebGLRenderTarget,
} from 'three';
import { viewFromLens } from '../lib/geometry.ts';
import { Caliper } from './caliper.ts';
import { LensBarrel } from './lens.ts';
import { type Look, lamp, metals, reflections } from './metal.ts';
import { BED, type FilmSet, ROOM_LINE } from './set.ts';
import { type Box, EYE, PHONE_SHAPE, type Point, type Pose, ROOM } from './story.ts';

/** What the window of the room looks out on. */
const SKY = '#F6F1F8';
const NEAR = 0.02, FAR = 90;

export class Stage {
  readonly barrel: LensBarrel;
  readonly caliper: Caliper;
  private readonly renderer: WebGLRenderer;
  private readonly eye = new PerspectiveCamera();
  private readonly crew = new PerspectiveCamera();
  private readonly screen = new OrthographicCamera(0, 1, 0, -1, -3000, 3000);
  private readonly table = new Scene();
  private readonly shades = new Scene();
  private readonly tools = new Scene();
  private readonly lamp = lamp();
  private readonly veil: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly border: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly printShade = new Shade('#2A1836', 0.34);
  private readonly barrelShade = new Shade('#1B1024', 0.44);
  private readonly caliperShade = new Shade('#1B1024', 0.4);
  private readonly small = new WebGLRenderTarget(320, 240, { type: HalfFloatType, samples: 4 });
  private readonly paper: Color;
  private readonly sky = new Color(SKY);
  private width = 1;
  private height = 1;

  constructor(canvas: HTMLCanvasElement, private readonly set: FilmSet, look: Look) {
    this.renderer = new WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.autoClear = false;
    this.paper = new Color(look.paper);
    const shine = reflections(this.renderer, look), made = metals(look, shine);
    this.barrel = new LensBarrel(made, look);
    this.caliper = new Caliper(made, look);
    this.shades.add(this.barrelShade.mesh, this.caliperShade.mesh);
    this.tools.add(this.barrel.group, this.caliper.group, this.lamp);

    const flat = (color: string, order: number) => {
      const quad = new Mesh(new PlaneGeometry(1, 1), new MeshBasicMaterial({ color, transparent: true, depthTest: false, depthWrite: false, toneMapped: false }));
      quad.renderOrder = order;
      quad.frustumCulled = false;
      this.table.add(quad);
      return quad;
    };
    this.veil = flat(look.paper, 0);
    this.printShade.mesh.renderOrder = 1;
    this.table.add(this.printShade.mesh);
    this.border = flat('#FDFCFE', 2);
    set.screen.material.map = this.small.texture;
  }

  get canvas() { return this.renderer.domElement; }

  resize(width: number, height: number, density: number) {
    [this.width, this.height] = [width, height];
    this.renderer.setPixelRatio(density);
    this.renderer.setSize(width, height, false);
    Object.assign(this.screen, { right: width, bottom: -height }).updateProjectionMatrix();
    this.lamp.position.set(width * 0.66, 60, 900);
  }

  draw(pose: Pose) {
    const { renderer, set } = this, print = pose.print, border = pose.border;
    const shown = print.y < this.height && print.y + print.height > 0;
    const whole: Box = { x: 0, y: 0, width: this.width, height: this.height };
    set.arrange(pose);
    renderer.setScissorTest(false);

    if (pose.studio > 0.001) {
      const open = set.asThePhoneSeesIt(pose);
      this.look(pose.lens, PHONE_SHAPE);
      renderer.setRenderTarget(this.small);
      renderer.setClearColor(this.sky);
      renderer.clear();
      renderer.render(set.scene, this.eye);
      renderer.setRenderTarget(null);
      open();
    }

    renderer.setViewport(0, 0, this.width, this.height);
    renderer.setClearColor(this.paper);
    renderer.clear();
    this.aim(pose);
    if (pose.studio > 0.001) renderer.render(set.scene, this.crew);

    place(this.veil, whole);
    this.veil.material.opacity = 1 - pose.studio;
    this.veil.visible = pose.studio < 0.999 && pose.studio > 0.001;
    this.border.visible = this.printShade.mesh.visible = shown && border > 0.3;
    const outer = grow(print, border), lift = Math.min(1, border / 6);
    place(this.border, outer);
    this.printShade.under(outer, 10 + outer.height * 0.05, outer.height * 0.045, lift);
    renderer.clearDepth();
    renderer.render(this.table, this.screen);

    if (shown) {
      const close = set.asThePhoneSeesIt(pose);
      this.look(pose.lens, pose.shape);
      const y = this.height - print.y - print.height;
      renderer.setViewport(print.x, y, print.width, print.height);
      renderer.setScissor(print.x, y, print.width, print.height);
      renderer.setScissorTest(true);
      renderer.setClearColor(this.sky);
      renderer.clear();
      renderer.render(set.scene, this.eye);
      close();
      renderer.setScissorTest(false);
      renderer.setViewport(0, 0, this.width, this.height);
    }

    this.barrel.fit(pose.barrel);
    this.barrel.turn(pose.ring);
    this.barrel.span(pose.ring, ...pose.range);
    // The rim is round, so its shadow starts well below the top.
    const { barrel } = pose, wide = barrel.width, rim = barrel.y + barrel.height - wide * LensBarrel.height;
    this.barrelShade.under({ x: barrel.x + wide * 0.06, y: rim + wide * 0.14, width: wide * 0.88, height: wide }, wide * 0.075, 0, 1);
    const raised = this.caliper.hold(outer, border, pose.caliper, 0);
    const beam = { x: outer.x - outer.width * 0.1, y: outer.y - outer.height * 0.15 - raised, width: outer.width * 1.2, height: outer.height * 0.1 };
    this.caliperShade.under(beam, 9, 9, pose.caliper);
    renderer.render(this.shades, this.screen);
    renderer.clearDepth();
    renderer.render(this.tools, this.screen);
  }

  /** The middle of each measuring line on the screen, for the labels. Call after `draw`. */
  spotOfRoom(pose: Pose) { return this.whereIs([ROOM_LINE.x, ROOM_LINE.y, (-ROOM.depth * pose.depth) / 2]); }
  spotOfBed(pose: Pose) { return this.whereIs([BED.side, BED.top, (-(BED.near + BED.head) * pose.depth) / 2]); }

  /** Swaps in the large pictures. */
  sharpen(folder: string) { return this.set.sharpen(folder); }

  private whereIs(point: Point): { x: number; y: number } {
    const spot = new Vector3(...point).project(this.crew);
    return { x: ((spot.x + 1) / 2) * this.width, y: ((1 - spot.y) / 2) * this.height };
  }

  /** The phone's own view. */
  private look(lens: number, shape: number) {
    const { tanX, tanY } = viewFromLens(lens, shape);
    this.eye.position.set(0, EYE, 0);
    this.eye.projectionMatrix.makePerspective(-NEAR * tanX, NEAR * tanX, NEAR * tanY, -NEAR * tanY, NEAR, FAR);
    this.eye.projectionMatrixInverse.copy(this.eye.projectionMatrix).invert();
  }

  /** The studio camera. A 36 x 24 picture fills the set's box, and the view goes on past its edges. */
  private aim({ shot, set }: Pose) {
    const width = Math.min(set.width, set.height * 1.5), height = width / 1.5;
    const x = set.x + (set.width - width) / 2, y = set.y + (set.height - height) / 2;
    Object.assign(this.crew, { fov: (360 / Math.PI) * Math.atan(12 / shot.focal), near: 0.5, far: 80 });
    this.crew.setViewOffset(width, height, -x, -y, this.width, this.height);
    this.crew.position.set(...shot.from);
    this.crew.lookAt(...shot.to);
    this.crew.updateMatrixWorld();
  }

  /** Gets every shape and picture ready, so the first move does not stutter. */
  async warmUp(pose: Pose) {
    this.set.arrange({ ...pose, opened: 1, roomLine: 1, bedLine: 1 });
    this.aim(pose);
    await this.renderer.compileAsync(this.set.scene, this.crew);
    await this.renderer.compileAsync(this.tools, this.screen);
  }

  dispose() { this.small.dispose(); this.renderer.dispose(); }
}

const grow = (box: Box, by: number): Box => ({ x: box.x - by, y: box.y - by, width: box.width + 2 * by, height: box.height + 2 * by });

function place(quad: Mesh, box: Box) {
  quad.position.set(box.x + box.width / 2, -(box.y + box.height / 2), 0);
  quad.scale.set(box.width, box.height, 1);
}

/** The soft shadow of a box. */
class Shade {
  readonly mesh: Mesh<PlaneGeometry, ShaderMaterial>;

  constructor(color: string, private readonly power: number) {
    this.mesh = new Mesh(new PlaneGeometry(1, 1), new ShaderMaterial({
      transparent: true, depthTest: false, depthWrite: false,
      uniforms: { color: { value: new Color(color) }, power: { value: power }, size: { value: new Vector2() }, box: { value: new Vector2() }, soft: { value: 1 } },
      vertexShader: 'varying vec2 at; uniform vec2 size; void main() { at = position.xy * size; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: `
        varying vec2 at; uniform vec3 color; uniform vec2 box; uniform float power, soft;
        vec2 erf(vec2 x) { vec2 a = abs(x), s = sign(x); a = 1.0 + (0.278393 + (0.230389 + 0.078108 * a * a) * a) * a; a *= a; return s - s / (a * a); }
        void main() {
          vec2 lit = 0.5 * (erf((box + at) / (1.4142 * soft)) + erf((box - at) / (1.4142 * soft)));
          gl_FragColor = vec4(color, power * lit.x * lit.y);
          #include <colorspace_fragment>
        }`,
    }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = -5;
  }

  under(box: Box, soft: number, down: number, strength: number) {
    const { uniforms } = this.mesh.material, reach = grow({ ...box, y: box.y + down }, soft * 3);
    place(this.mesh, reach);
    uniforms.size.value.set(reach.width, reach.height);
    uniforms.box.value.set(box.width / 2, box.height / 2);
    uniforms.soft.value = soft;
    uniforms.power.value = this.power * strength;
    this.mesh.visible = strength > 0.001;
  }
}

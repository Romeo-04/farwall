/**
 * The room and the film set around it. The light is painted into the pictures, so nothing here is lit.
 *
 * Metres, x right, y up, -z into the room, the phone's eye at (0, EYE, 0). The one trick: when every
 * depth is multiplied by k and the lens by k too, the photo does not change.
 */
import {
  BoxGeometry, BufferGeometry, Color, Float32BufferAttribute, Group, LineBasicMaterial, LineSegments, type Material, Mesh, MeshBasicMaterial,
  type Object3D, PlaneGeometry, SRGBColorSpace, Scene, type Texture, TextureLoader,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { viewFromLens } from '../lib/geometry.ts';
import { EYE, PHONE_SHAPE, type Pose, ROOM } from './story.ts';

/** The bed in the baked room: where its near end and its head are. */
export const BED = { near: 1.31, head: 3.31, top: 0.6, side: 0.86 };
const GROUND = -0.14;
const GROUND_SIZE = 16;
/** The measuring line along the room lies on the ground beside it. */
export const ROOM_LINE = { x: ROOM.width / 2 + 0.42, y: GROUND + 0.012 };
/** How far the lines that show the phone's view reach. */
const CONE = 0.62;

/** Parts that get longer with the room. The far wall only moves. The rest stays where it is. */
const LONGER = ['left', 'right', 'floor', 'ceiling', 'bed', 'furniture', 'picture', 'back_left', 'back_right', 'deck', 'lid'];
const PUSHED = ['far', 'back_far'];
const BACKSTAGE = ['back_far', 'back_left', 'back_right', 'deck', 'lid', 'rails', 'lamp', 'tripod', 'phone'];
const FLIES_UP = ['lid', 'ceiling'];
const SLIDES_OFF = ['right', 'back_right', 'picture'];
const PICTURES = ['far', 'walls', 'bed', 'things', 'set'] as const;

export class FilmSet {
  readonly scene = new Scene();
  private readonly parts = new Map<string, Group>();
  private readonly paint = new Map<string, MeshBasicMaterial>();
  private readonly outside: Object3D[] = [];
  private readonly cone: LineSegments;
  private readonly depthLine: Mesh<BoxGeometry, Material>;
  private readonly bedLine: Mesh<BoxGeometry, Material>;
  private readonly roomShadow: Mesh;
  /** The phone's small screen. The stage draws the live photo on it. */
  readonly screen: Mesh<PlaneGeometry, MeshBasicMaterial>;

  private constructor(model: Object3D, shadows: Texture[], ink: Color) {
    for (const name of PICTURES) this.paint.set(name, new MeshBasicMaterial({ toneMapped: false }));
    for (const node of [...model.children]) {
      const holder = new Group();
      const paint = this.paint.get(node.userData.texture as string);
      node.traverse((child) => { if (child instanceof Mesh && paint) child.material = paint; });
      holder.add(node);
      this.parts.set(node.name, holder);
      this.scene.add(holder);
    }
    const plane = new PlaneGeometry(GROUND_SIZE, GROUND_SIZE).rotateX(-Math.PI / 2).translate(0, 0, -ROOM.depth / 2);
    const [room, gear] = shadows.map((alphaMap, i) => {
      const shadow = new Mesh(plane, new MeshBasicMaterial({ color: ink, alphaMap, transparent: true, opacity: 0.62, depthWrite: false, toneMapped: false }));
      shadow.position.y = GROUND + 0.001 * i;
      shadow.renderOrder = -2 + i;
      this.outside.push(shadow);
      this.scene.add(shadow);
      return shadow;
    });
    void gear;
    this.roomShadow = room;

    const line = new LineBasicMaterial({ color: ink, toneMapped: false });
    this.cone = new LineSegments(new BufferGeometry().setAttribute('position', new Float32BufferAttribute(new Float32Array(16 * 3), 3)), line);
    // Measuring lines are a drawing on top of the set, so nothing hides them.
    const solid = () => new MeshBasicMaterial({ color: ink, toneMapped: false, depthTest: false, transparent: true });
    this.depthLine = ruler(solid());
    this.bedLine = ruler(solid());
    this.screen = new Mesh(new PlaneGeometry(0.068 * PHONE_SHAPE, 0.068), new MeshBasicMaterial({ toneMapped: false }));
    this.screen.position.set(0, EYE, 0.0095);
    this.outside.push(this.cone, this.depthLine, this.bedLine, this.screen);
    this.scene.add(this.cone, this.depthLine, this.bedLine, this.screen);
  }

  /** Loads the shapes and the small pictures. Call `sharpen` afterwards for the large ones. */
  static async load(folder: string, ink: string): Promise<FilmSet> {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), pictures = new TextureLoader();
    const [model, room, gear, ...small] = await Promise.all([
      loader.loadAsync(`${folder}room.glb`), pictures.loadAsync(`${folder}shadow-room.webp`), pictures.loadAsync(`${folder}shadow-gear.webp`),
      ...PICTURES.map((name) => pictures.loadAsync(`${folder}${name}-s.webp`)),
    ]);
    const set = new FilmSet(model.scene, [room, gear], new Color(ink));
    PICTURES.forEach((name, i) => set.wear(name, small[i]));
    return set;
  }

  async sharpen(folder: string): Promise<void> {
    const pictures = new TextureLoader();
    const large = await Promise.all(PICTURES.map((name) => pictures.loadAsync(`${folder}${name}.webp`)));
    PICTURES.forEach((name, i) => this.wear(name, large[i]));
  }

  private wear(name: string, texture: Texture) {
    texture.flipY = false;
    texture.colorSpace = SRGBColorSpace;
    texture.anisotropy = 8;
    const paint = this.paint.get(name)!;
    paint.map?.dispose();
    paint.map = texture;
    paint.needsUpdate = true;
  }

  /** Puts every part where the pose says. Lid and wall go far enough to leave a tall phone screen too. */
  arrange(pose: Pose) {
    for (const name of LONGER) this.parts.get(name)?.scale.setZ(pose.depth);
    for (const name of PUSHED) this.parts.get(name)?.position.setZ(-ROOM.depth * (pose.depth - 1));
    for (const name of FLIES_UP) this.parts.get(name)?.position.setY(11 * pose.opened);
    for (const name of SLIDES_OFF) this.parts.get(name)?.position.setX(8 * pose.opened);
    this.roomShadow.scale.setZ(pose.depth);
    this.shapeCone(pose);
    drawRuler(this.depthLine, ROOM_LINE.x, ROOM_LINE.y, 0, -ROOM.depth * pose.depth, pose.roomLine);
    drawRuler(this.bedLine, BED.side, BED.top, -BED.near * pose.depth, -BED.head * pose.depth, pose.bedLine);
    this.cone.visible = pose.opened > 0.02;
  }

  /** What the phone sees: the closed room, without the crew's side of it. Returns a function that undoes this. */
  asThePhoneSeesIt(pose: Pose): () => void {
    for (const thing of this.outside) thing.visible = false;
    for (const name of BACKSTAGE) this.parts.get(name)!.visible = false;
    for (const name of FLIES_UP) this.parts.get(name)!.position.y = 0;
    for (const name of SLIDES_OFF) this.parts.get(name)!.position.x = 0;
    return () => {
      for (const thing of this.outside) thing.visible = true;
      for (const name of BACKSTAGE) this.parts.get(name)!.visible = true;
      this.arrange(pose);
    };
  }

  private shapeCone(pose: Pose) {
    const view = viewFromLens(pose.lens, pose.shape), x = view.tanX * CONE, y = view.tanY * CONE;
    const eye = [0, EYE, 0], corners = [[-x, -y], [x, -y], [x, y], [-x, y]].map(([a, b]) => [a, EYE + b, -CONE]);
    const place = this.cone.geometry.getAttribute('position') as Float32BufferAttribute;
    place.copyArray(corners.flatMap((corner, i) => [...eye, ...corner, ...corner, ...corners[(i + 1) % 4]]));
    place.needsUpdate = true;
    this.cone.geometry.computeBoundingSphere();
  }
}

/** A measuring line with a short stroke at each end. Its first child is the line, the others the ends. */
function ruler(paint: Material): Mesh<BoxGeometry, Material> {
  const line = new Mesh(new BoxGeometry(0.018, 0.006, 1), paint);
  for (const end of [-0.5, 0.5]) {
    const stroke = new Mesh(new BoxGeometry(0.2, 0.006, 0.018), paint);
    stroke.position.z = end;
    line.add(stroke);
  }
  return line;
}

/** Draws the line from its near end. `drawn` runs from 0, not there yet, to 1, the whole length. */
function drawRuler(line: Mesh<BoxGeometry, Material>, x: number, y: number, from: number, to: number, drawn: number) {
  const end = from + (to - from) * drawn, long = Math.max(0.001, Math.abs(end - from));
  line.visible = drawn > 0.01;
  line.material.opacity = Math.min(1, drawn * 4);
  line.position.set(x, y, (from + end) / 2);
  line.scale.z = long;
  for (const stroke of line.children) stroke.scale.z = 1 / long;
}

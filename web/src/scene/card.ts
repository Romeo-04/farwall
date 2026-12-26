/** The photo as a card: it turns over around its upright middle line, and there is another photo on its back. */
import { Color, Group, HalfFloatType, LinearMipmapLinearFilter, type Matrix4, Mesh, MeshBasicMaterial, PlaneGeometry, type Texture, WebGLRenderTarget } from 'three';
import { type Box, mix } from './story.ts';

/** How far away the eye is, in widths of the card. Nearer, and the turn looks deeper. */
const EYE_AWAY = 2.2;

export class Card {
  readonly group = new Group();
  /** The stage draws the photo of the room on it. */
  readonly front = new WebGLRenderTarget(1, 1, { type: HalfFloatType, samples: 4, generateMipmaps: true, minFilter: LinearMipmapLinearFilter, anisotropy: 8 });
  /** Until it is here, the back is white paper. */
  back: Texture | undefined;
  private readonly paper: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly photo: Mesh<PlaneGeometry, MeshBasicMaterial>;
  private readonly white: Color;

  constructor(paper: string) {
    this.white = new Color(paper);
    const sheet = (map: Texture | null, order: number) => {
      const quad = new Mesh(new PlaneGeometry(1, 1), new MeshBasicMaterial({ map, transparent: true, depthTest: false, depthWrite: false, toneMapped: false }));
      Object.assign(quad, { renderOrder: order, frustumCulled: false, matrixAutoUpdate: false });
      this.group.add(quad);
      return quad;
    };
    this.paper = sheet(null, 3);
    this.photo = sheet(this.front.texture, 4);
  }

  /** Puts the card there. Returns the box that it covers, for its shadow. */
  turn(outer: Box, photo: Box, turned: number): Box {
    const over = turned >= 0.5, angle = Math.PI * (Number(over) - turned), wide = Math.abs(Math.cos(angle)), away = EYE_AWAY * outer.width;
    const map = over ? this.back : this.front.texture, light = mix(0.72, 1, wide); // It catches less light from the side.
    this.photo.visible = map !== undefined;
    if (map) this.photo.material.map = map;
    this.photo.material.color.setScalar(light);
    this.paper.material.color.copy(this.white).multiplyScalar(light);
    lean(this.paper.matrix, outer, angle, away);
    lean(this.photo.matrix, photo, angle, away);
    this.group.updateMatrixWorld(true);
    return { ...outer, x: outer.x + (outer.width * (1 - wide)) / 2, width: outer.width * wide };
  }

  dispose() { this.front.dispose(); this.back?.dispose(); }
}

/** A sheet one unit wide and tall, turned by the angle and seen from a point, as one matrix. So it fits on the flat page as it is. */
function lean(matrix: Matrix4, { x, y, width, height }: Box, angle: number, away: number) {
  const middle = { x: x + width / 2, y: -(y + height / 2) }, nearer = (width * Math.sin(angle)) / away;
  matrix.set(
    width * Math.cos(angle) + middle.x * nearer, 0, 0, middle.x,
    middle.y * nearer, height, 0, middle.y,
    0, 0, 0, 0,
    nearer, 0, 0, 1,
  );
}

/**
 * The lens in your hand: a barrel seen from behind and above, pointing into the room.
 * Its ring carries the lens numbers, and the marigold line says which one is set.
 *
 * Built in its own units, 100 to the radius of the grip. Up the barrel is y, the side facing us is z.
 */
import { BufferGeometry, CylinderGeometry, DoubleSide, Float32BufferAttribute, Group, LatheGeometry, type Material, Mesh, MeshStandardMaterial, Vector2 } from 'three';
import { ENGRAVED, type Look, type Metals, engraving } from './metal.ts';
import { type Box, LONGEST, WIDEST, clamp } from './story.ts';

const TILT = (31 * Math.PI) / 180;
/** Radians of ring per e-fold of lens, so equal steps of zoom are equal turns. */
const TURN = 2.05;
const MIDDLE = Math.sqrt(WIDEST * LONGEST);
const NUMBERS = [13, 16, 20, 26, 35];
const NAMES: Record<number, string> = { 13: '0.5x', 26: '1x' };
const RING = { from: 45, to: 74, radius: 97.4 };
const FIXED = { from: 75.6, to: 91, radius: 96 };
/** Lowest and highest part of the barrel on the screen, in its own units. */
const SEEN = { low: 38, high: 176 };

/** How far around the ring a lens sits. */
export const angleOf = (lens: number) => TURN * Math.log(lens / MIDDLE);
export const lensAt = (angle: number) => clamp(MIDDLE * Math.exp(angle / TURN), WIDEST, LONGEST);

export class LensBarrel {
  readonly group = new Group();
  private readonly ring = new Group();
  private readonly range: Mesh<BufferGeometry, Material>[];
  private size = 1;
  private marked = [0, 0];

  constructor(metals: Metals, look: Look) {
    const barrel = new Group();
    barrel.rotation.x = -TILT;
    this.group.add(barrel);

    const numbers = metals.silver.clone();
    numbers.map = this.engrave(look);
    numbers.roughness = 0.36;
    numbers.metalness = 0.9;
    this.ring.add(
      scallops(26, 100, 0, 43, metals.grip),
      turned([[96.4, RING.from - 1.6], [RING.radius, RING.from - 0.8], [RING.radius, RING.from]], metals.silver),
      band(RING.radius, RING.from, RING.to, numbers),
      turned([[RING.radius, RING.to], [RING.radius, RING.to + 0.3], [96, RING.to + 1.2]], metals.silver),
    );
    barrel.add(
      this.ring,
      turned([[90, -120], [90, -3], [94, -1], [94, 100]], metals.dark),
      turned([[93, FIXED.from - 0.6], [FIXED.radius, FIXED.from], [FIXED.radius, FIXED.to], [94.6, FIXED.to + 1]], metals.dark),
      turned([[94.4, 93], [95, 93.8], [95, 99], [94, 100.4], [86.5, 116], [86, 117], [86, 132]], metals.silver),
      turned([[86, 131], [90.6, 132], [91.4, 133], [91.4, 146], [90.6, 147], [80, 147.4], [80, 138]], metals.dark),
    );
    const index = new Mesh(new CylinderGeometry(FIXED.radius + 0.5, FIXED.radius + 0.5, FIXED.to - FIXED.from - 1.2, 3, 1, true, -0.013, 0.026), metals.mark);
    index.position.y = (FIXED.from + FIXED.to) / 2 - 0.4;
    barrel.add(index);

    const pale = new MeshStandardMaterial({ color: look.sheet, metalness: 0, roughness: 0.6, emissive: look.sheet, emissiveIntensity: 0.25, side: DoubleSide });
    this.range = [new Mesh(new BufferGeometry(), pale), new Mesh(new BufferGeometry(), pale), new Mesh(new BufferGeometry(), pale)];
    barrel.add(...this.range);
    this.turn(26);
  }

  turn(lens: number) { this.ring.rotation.y = -angleOf(clamp(lens, WIDEST * 0.92, LONGEST * 1.08)); }

  /** Marks how sure the answer is, the way a lens shows its depth of field. Nothing to mark hides it. */
  span(value: number, low: number, high: number) {
    const [from, to] = [angleOf(low) - angleOf(value), angleOf(high) - angleOf(value)];
    const shown = to - from > 0.004;
    for (const mark of this.range) mark.visible = shown;
    if (!shown || (from === this.marked[0] && to === this.marked[1])) return;
    this.marked = [from, to];
    const middle = FIXED.from + 6, radius = FIXED.radius + 0.45;
    const strip = (start: number, long: number, y: number, tall: number) =>
      new CylinderGeometry(radius, radius, tall, 24, 1, true, start, long).translate(0, y, 0);
    const shapes = [strip(from, to - from, middle, 1.1), strip(from - 0.008, 0.016, middle - 2, 5), strip(to - 0.008, 0.016, middle - 2, 5)];
    this.range.forEach((mark, i) => { mark.geometry.dispose(); mark.geometry = shapes[i]; });
  }

  /** Puts the barrel in its box: as wide as the box, standing on its lower edge. */
  fit(box: Box) {
    this.size = box.width / 200;
    this.group.scale.setScalar(this.size);
    this.group.position.set(box.x + box.width / 2, -(box.y + box.height) - SEEN.low * this.size, 0);
  }

  /** The radius on the screen, for turning a drag into degrees. */
  get radius() { return 100 * this.size; }
  /** How tall the visible barrel is for one unit of width. */
  static readonly height = (SEEN.high - SEEN.low) / 200;

  private engrave(look: Look) {
    const around = 2 * Math.PI * RING.radius, tall = RING.to - RING.from;
    return engraving(around, tall, 6, '#ffffff', (pen) => {
      const at = (lens: number) => around / 2 + angleOf(lens) * RING.radius;
      pen.fillStyle = ENGRAVED;
      for (let lens = WIDEST; lens <= LONGEST; lens++) {
        const long = NUMBERS.includes(lens);
        pen.fillRect(at(lens) - (long ? 0.6 : 0.3), 0, long ? 1.2 : 0.6, long ? 5.6 : 3.4);
      }
      pen.textAlign = 'center';
      pen.textBaseline = 'alphabetic';
      for (const lens of NUMBERS) {
        pen.font = `640 13.5px ${look.font}`;
        pen.fillText(String(lens), at(lens), 17.8);
        pen.font = `560 6.4px ${look.font}`;
        if (NAMES[lens]) pen.fillText(NAMES[lens], at(lens), 26);
      }
    });
  }
}

/** A ring turned on a lathe. Points are [radius, height], from the near end to the far one. */
function turned(points: [number, number][], material: Material): Mesh {
  return new Mesh(new LatheGeometry(points.map(([r, y]) => new Vector2(r, y)), 128, -Math.PI, 2 * Math.PI), material);
}

/** A plain ring whose picture starts at the back, so its middle faces us. */
function band(radius: number, from: number, to: number, material: Material): Mesh {
  return turned([[radius, from], [radius, to]], material);
}

/** The grip: grooves cut along the ring, ending just before its edges. */
function scallops(count: number, radius: number, from: number, to: number, material: Material): Mesh {
  const around = count * 16;
  const rows: [number, number, number][] = [ // height, how much smaller, how deep the grooves are
    [from, 3, 0], [from + 1.6, 0.5, 0], [from + 3, 0, 0], [from + 5.5, 0, 0.35], [from + 8.5, 0, 1],
    [to - 8.5, 0, 1], [to - 5.5, 0, 0.35], [to - 3, 0, 0], [to - 1.6, 0.5, 0], [to, 3, 0],
  ];
  const places: number[] = [], faces: number[] = [];
  for (const [y, smaller, depth] of rows) {
    for (let i = 0; i <= around; i++) {
      const angle = (i / around) * 2 * Math.PI, along = ((i / 16) % 1) / 0.5;
      const r = radius - smaller - depth * (along < 1 ? 5.5 * Math.sin(Math.PI * along) ** 0.8 : 0);
      places.push(r * Math.sin(angle), y, r * Math.cos(angle));
    }
  }
  const wide = around + 1;
  for (let row = 0; row < rows.length - 1; row++) {
    for (let i = 0; i < around; i++) {
      const a = row * wide + i, b = a + 1, c = a + wide, d = c + 1;
      faces.push(a, b, d, a, d, c);
    }
  }
  const shape = new BufferGeometry().setAttribute('position', new Float32BufferAttribute(places, 3));
  shape.setIndex(faces);
  shape.computeVertexNormals();
  return new Mesh(shape, material);
}

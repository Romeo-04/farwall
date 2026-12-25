/**
 * The caliper that measures the stretch. It holds the photo's left and right edges. Its scale starts
 * at the width the photo should have, so the number at the line is the stretch.
 *
 * Built in its own units, x right and y up from the photo's top left corner.
 */
import { BoxGeometry, CylinderGeometry, ExtrudeGeometry, Group, type Material, Mesh, MeshStandardMaterial, Path, Shape } from 'three';
import { ENGRAVED, type Look, type Metals, brushed, engraving } from './metal.ts';
import type { Box } from './story.ts';

/** What is engraved on the beam: 1.0 lies `trueWidth` from the fixed jaw, the marks run from `from` to `to`, the steel to `end`. */
export interface Rule { trueWidth: number; from: number; to: number; end: number }
/** The height of the numbers. Where the whole tool is small they have to be larger to stay readable. */
const NUMBERS = 10.5;
/** For a 4:3 photo that is 300 units tall and is pulled to 1.2. */
export const PULL_RULE: Rule = { trueWidth: 400, from: 1, to: 1.2, end: 590 };
/** How far the tool reaches past the photo: the fixed jaw to the left, the slider to the right. */
export const REACH = { left: 60, right: 92, above: 84 };

const BEAM = { from: -74, low: 30, high: 62 };

export class Caliper {
  readonly group = new Group();
  private readonly slider = new Group();
  private readonly fixed = new Group();
  private readonly beam = new Group();
  private readonly steel: MeshStandardMaterial;
  private end = 0;

  constructor(metals: Metals, private readonly look: Look) {
    const steel = this.steel = metals.silver.clone();
    steel.roughness = 0.42;
    steel.map = brushed([260, 40]);
    // The jaws taper to a point and close on the photo's edges at x = 0.
    this.fixed.add(plate([[0, 26], [0, -86], [-9, -92], [-17, -84], [-44, 8], [-60, 24], [-60, 70], [-46, 80], [-12, 80], [0, 68]], 9, -1, steel));
    this.slider.add(
      plate([[0, 26], [0, -86], [9, -92], [17, -84], [44, 8], [58, 22], [92, 22], [92, 70], [-52, 70], [-52, 26]], 9, 3, steel,
        [[-40, 34], [-40, 59], [44, 59], [44, 34]]),
    );
    const line = new Mesh(new BoxGeometry(2.2, 9, 1.4), metals.mark);
    line.position.set(0, 30.5, 14.4);
    const wheel = new Mesh(new CylinderGeometry(15, 15, 13, 40, 1), metals.grip);
    wheel.rotation.x = Math.PI / 2;
    wheel.position.set(68, 20, 4);
    const lock = new Mesh(new CylinderGeometry(7, 7, 14, 28, 1), metals.dark);
    lock.position.set(66, 77, 7);
    this.slider.add(line, wheel, lock);
    this.group.add(this.beam, this.fixed, this.slider);
    this.rule(PULL_RULE);
  }

  /** Makes a new beam with this scale on it. */
  rule({ trueWidth, from, to, end }: Rule, numbers = NUMBERS) {
    for (const part of [...this.beam.children] as Mesh<BoxGeometry, Material | Material[]>[]) {
      part.geometry.dispose();
      const face = Array.isArray(part.material) ? part.material[4] as MeshStandardMaterial : undefined;
      face?.map?.dispose();
      face?.dispose();
      part.removeFromParent();
    }
    const { steel } = this, start = from * trueWidth - 40, wide = Math.min(to * trueWidth + 40, end - 4) - start, tall = BEAM.high - BEAM.low - 4;
    // On a small photo the marks move together: every other number goes, then the finest marks.
    const every = trueWidth * 0.1 > numbers * 2.4 ? 10 : 20, finest = trueWidth * 0.01 > numbers * 0.2 ? 1 : 5;
    const scale = new MeshStandardMaterial().copy(steel);
    scale.metalness = 0.85;
    scale.map = engraving(wide, tall, 10, '#ffffff', (pen) => {
      pen.fillStyle = ENGRAVED;
      pen.textAlign = 'center';
      pen.font = `680 ${numbers}px ${this.look.font}`;
      for (let step = Math.round(from * 100); step <= Math.round(to * 100); step++) {
        if (step % finest) continue;
        const long = step % 5 === 0, at = (step / 100) * trueWidth - start;
        pen.fillRect(at - (long ? 0.6 : 0.4), tall - (long ? 10.5 : 6.5), long ? 1.2 : 0.8, long ? 10.5 : 6.5);
        const below = (tall - 10.5) / 2 + numbers * 0.35;
        if (step % every === 0 && at + numbers < wide) pen.fillText((step / 100).toFixed(1), at, below); // None is cut in half at the end.
      }
    });
    const face = new Mesh(new BoxGeometry(wide, tall, 0.4), [steel, steel, steel, steel, scale, steel]);
    face.position.set(start + wide / 2, (BEAM.low + BEAM.high) / 2, 8.4);
    this.beam.add(plate([[BEAM.from, BEAM.low], [end, BEAM.low], [end, BEAM.high], [BEAM.from, BEAM.high]], 6, 0, steel), face);
    this.end = end;
  }

  /**
   * `print` is the photo with its border. The jaws close on it. `held` runs from 0, above the screen, to 1.
   * Returns how far it is raised, and the beam's place on the screen when it is not.
   */
  hold(print: Box, border: number, held: number, unit: number): { raised: number; beam: Box } {
    const edge = border / unit, raised = (1 - held) * (print.y + 180 * unit), left = print.x + border, top = print.y + border;
    this.group.scale.setScalar(unit);
    this.group.position.set(left, raised - top, 0);
    this.group.rotation.x = -0.12;
    this.fixed.position.x = -edge;
    this.beam.position.set(edge, 0, 0);
    this.slider.position.x = (print.width - 2 * border) / unit + edge;
    this.group.visible = held > 0.001;
    return { raised, beam: { x: left + (BEAM.from + 24) * unit, y: print.y - 46 * unit, width: (this.end - BEAM.from - 64) * unit, height: 31 * unit } };
  }
}

/** A flat piece of steel with this outline and rounded edges. */
function plate(points: [number, number][], thick: number, z: number, material: Material, hole?: [number, number][]) {
  const shape = new Shape(), [first, ...rest] = points;
  shape.moveTo(...first);
  for (const point of rest) shape.lineTo(...point);
  if (hole) {
    const cut = new Path(), [start, ...others] = hole;
    cut.moveTo(...start);
    for (const point of others) cut.lineTo(...point);
    shape.holes.push(cut);
  }
  const solid = new ExtrudeGeometry(shape, { depth: thick, bevelEnabled: true, bevelSize: 1.1, bevelThickness: 1.4, bevelSegments: 3, bevelOffset: -1.1 });
  return new Mesh(solid, material).translateZ(z);
}

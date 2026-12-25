/**
 * The caliper that measures the stretch. It holds the photo's left and right edges. Its scale starts
 * at the width the photo should have, so the number at the line is the stretch.
 *
 * Built in units of 300 to the photo's height, x right and y up from the photo's top left corner.
 */
import { BoxGeometry, CylinderGeometry, ExtrudeGeometry, Group, type Material, Mesh, MeshStandardMaterial, Path, Shape } from 'three';
import { ENGRAVED, type Look, type Metals, brushed, engraving } from './metal.ts';
import { type Box, PHONE_SHAPE } from './story.ts';

const TALL = 300;
const TRUE_WIDTH = TALL * PHONE_SHAPE;
const BEAM = { from: -74, to: 590, low: 30, high: 62 };
const SCALE = { from: TRUE_WIDTH - 40, to: TRUE_WIDTH * 1.2 + 40 };

export class Caliper {
  readonly group = new Group();
  private readonly slider = new Group();
  private readonly fixed = new Group();
  private readonly beam = new Group();

  constructor(metals: Metals, look: Look) {
    const steel = metals.silver.clone();
    steel.roughness = 0.42;
    steel.map = brushed([260, 40]);
    const plate = (points: [number, number][], thick: number, z: number, material: Material, hole?: [number, number][]) => {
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
    };

    this.beam.add(plate([[BEAM.from, BEAM.low], [BEAM.to, BEAM.low], [BEAM.to, BEAM.high], [BEAM.from, BEAM.high]], 6, 0, steel));
    const scale = new MeshStandardMaterial().copy(steel);
    scale.map = this.engrave(look);
    scale.metalness = 0.85;
    const face = new Mesh(new BoxGeometry(SCALE.to - SCALE.from, BEAM.high - BEAM.low - 4, 0.4), [steel, steel, steel, steel, scale, steel]);
    face.position.set((SCALE.from + SCALE.to) / 2, (BEAM.low + BEAM.high) / 2, 8.4);
    this.beam.add(face);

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
  }

  /** `print` is the photo with its border. The jaws close on it. */
  hold(print: Box, border: number, held: number, screenTop: number) {
    const size = (print.height - 2 * border) / TALL, edge = border / size, raised = (1 - held) * (print.y - screenTop + 180 * size);
    this.group.scale.setScalar(size);
    this.group.position.set(print.x + border, raised - print.y - border, 0);
    this.group.rotation.x = -0.12;
    this.fixed.position.x = -edge;
    this.beam.position.set(edge, 0, 0);
    this.slider.position.x = (print.width - 2 * border) / size + edge;
    this.group.visible = held > 0.001;
    return raised;
  }

  private engrave(look: Look) {
    const wide = SCALE.to - SCALE.from, tall = BEAM.high - BEAM.low - 4;
    return engraving(wide, tall, 10, '#ffffff', (pen) => {
      pen.fillStyle = ENGRAVED;
      const at = (stretch: number) => stretch * TRUE_WIDTH - SCALE.from;
      for (let step = 0; step <= 20; step++) {
        const long = step % 5 === 0;
        pen.fillRect(at(1 + step / 100) - (long ? 0.6 : 0.4), tall - (long ? 10.5 : 6.5), long ? 1.2 : 0.8, long ? 10.5 : 6.5);
      }
      pen.textAlign = 'center';
      pen.font = `680 10.5px ${look.font}`;
      for (const stretch of [1, 1.1, 1.2]) pen.fillText(stretch.toFixed(1), at(stretch), 12.4);
    });
  }
}

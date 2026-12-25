/**
 * What the lens barrel and the caliper are made of, and the small studio they reflect.
 * The set has its light painted in. The tools turn and slide, so theirs is real.
 */
import {
  CanvasTexture, Color, type ColorRepresentation, DoubleSide, Mesh, MeshBasicMaterial, MeshStandardMaterial, PlaneGeometry,
  PMREMGenerator, PointLight, RepeatWrapping, SRGBColorSpace, Scene, type Texture, type WebGLRenderer,
} from 'three';

export interface Look { paper: string; ink: string; plum: string; marigold: string; sheet: string; font: string }

/** Soft boxes around the tools, and a warm glow where the marigold wall would be. */
export function reflections(renderer: WebGLRenderer, look: Look): Texture {
  const room = new Scene();
  room.background = new Color('#6f6880');
  const panel = (color: ColorRepresentation, power: number, width: number, height: number, at: [number, number, number]) => {
    const light = new Mesh(new PlaneGeometry(width, height), new MeshBasicMaterial({ color: new Color(color).multiplyScalar(power), side: DoubleSide }));
    light.position.set(...at);
    light.lookAt(0, 0, 0);
    room.add(light);
  };
  // The top of the barrel mirrors what is above and a little behind us. Its sides mirror left and right.
  panel('#ffffff', 5.2, 5.2, 4.6, [-0.6, 7.2, 3.9]);
  panel('#ffffff', 2.4, 1.2, 9, [5.4, 4.6, 0.6]);
  panel('#fff0dc', 3.4, 1.6, 9, [-6.6, 3.6, -0.6]);
  panel('#d9d0ff', 2.2, 1.6, 9, [7.4, 1.4, -2.2]);
  panel(look.marigold, 2.6, 13, 5, [0, 2.6, -8]);
  // Flat steel that faces us mirrors what is just above our heads.
  panel('#ffffff', 0.72, 12, 3.4, [0, 2.4, 8.4]);
  panel('#120a1a', 1, 16, 7, [0, -4.4, 7]);
  panel('#2a1d38', 1, 16, 16, [0, -7, 0]);
  const maker = new PMREMGenerator(renderer);
  const { texture } = maker.fromScene(room, 0.035);
  maker.dispose();
  return texture;
}

/** The one lamp near the tools. It makes flat steel shade from one end to the other. */
export function lamp(): PointLight { return new PointLight('#ffffff', 0.5, 0, 0); }

export interface Metals {
  silver: MeshStandardMaterial;
  /** Dark anodised metal. */
  dark: MeshStandardMaterial;
  grip: MeshStandardMaterial;
  /** The marks that tell the answer. */
  mark: MeshBasicMaterial;
}

export function metals(look: Look, shine: Texture): Metals {
  const make = (color: string, metalness: number, roughness: number, glow = 1) =>
    new MeshStandardMaterial({ color, metalness, roughness, envMap: shine, envMapIntensity: glow });
  return {
    silver: make('#dedae6', 1, 0.3),
    dark: make('#33263f', 0.8, 0.4),
    grip: make('#2b2036', 0.35, 0.46),
    mark: new MeshBasicMaterial({ color: look.marigold }),
  };
}

/** Near black, because the light on the metal is several times brighter than white. */
export const ENGRAVED = '#07030c';

/** A strip of metal with things engraved in it. `draw` paints on a canvas whose units are the ones you ask for. */
export function engraving(width: number, height: number, density: number, base: string, draw: (pen: CanvasRenderingContext2D) => void): CanvasTexture {
  const canvas = document.createElement('canvas');
  canvas.width = Math.min(4096, Math.round(width * density));
  canvas.height = Math.round(height * density);
  const pen = canvas.getContext('2d')!;
  pen.fillStyle = base;
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.scale(canvas.width / width, canvas.height / height);
  draw(pen);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

/** Fine lines along the metal, as a grinder leaves them. One tile covers `size` units. */
export function brushed(size: [number, number]): CanvasTexture {
  const texture = engraving(256, 96, 1, '#ffffff', (pen) => {
    let seed = 7;
    const next = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 520; i++) {
      pen.fillStyle = `rgba(30, 16, 44, ${0.015 + next() * 0.05})`;
      const x = next() * 256, y = Math.floor(next() * 96), wide = 40 + next() * 200;
      pen.fillRect(x, y, wide, 1);
      pen.fillRect(x - 256, y, wide, 1);
    }
  });
  texture.wrapS = texture.wrapT = RepeatWrapping;
  texture.repeat.set(1 / size[0], 1 / size[1]);
  return texture;
}

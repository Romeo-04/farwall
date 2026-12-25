/** Flat pieces, measured in screen pixels from the top left corner: sheets, and the soft shadow of a box. */
import { Color, Mesh, OrthographicCamera, PlaneGeometry, ShaderMaterial, Vector2 } from 'three';
import type { Box } from './story.ts';

/** A camera whose units are the pixels of a page. */
export const pageCamera = () => new OrthographicCamera(0, 1, 0, -1, -3000, 3000);
export function fitPage(camera: OrthographicCamera, width: number, height: number) {
  Object.assign(camera, { right: width, bottom: -height }).updateProjectionMatrix();
}

export const grow = (box: Box, by: number): Box => ({ x: box.x - by, y: box.y - by, width: box.width + 2 * by, height: box.height + 2 * by });

export function place(quad: Mesh, box: Box) {
  quad.position.set(box.x + box.width / 2, -(box.y + box.height / 2), 0);
  quad.scale.set(box.width, box.height, 1);
}

export class Shade {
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

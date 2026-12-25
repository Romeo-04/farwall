/**
 * Lens and view geometry. The only place in the web code where these formulas live.
 * The Python twin is ml/farwall/geometry.py. Both must pass contract/geometry-cases.json.
 */

export const FILM_DIAGONAL_MM = Math.hypot(36, 24);
/** A phone's main camera: the yardstick for "deeper than it looks". */
export const NORMAL_LENS_MM = 26;
/** Every photo is squeezed to this size before the model sees it. */
export const FRAME = { width: 288, height: 224 };

/** What a photo shows, as tangents of the half angles across and up-down. */
export interface View { readonly tanX: number; readonly tanY: number }

/** The view of a lens on a photo whose width divided by height is `shape`. */
export function viewFromLens(lens: number, shape: number): View {
  const tanY = FILM_DIAGONAL_MM / (2 * lens) / Math.hypot(shape, 1);
  return { tanX: shape * tanY, tanY };
}

export const lensMm = (view: View) => FILM_DIAGONAL_MM / (2 * Math.hypot(view.tanX, view.tanY));
export const trueShape = (view: View) => view.tanX / view.tanY;
export const acrossDeg = (view: View) => angle(view.tanX);
export const updownDeg = (view: View) => angle(view.tanY);
export const diagonalDeg = (view: View) => angle(Math.hypot(view.tanX, view.tanY));

/** 1.0 for an untouched photo, 1.2 for one made 20% wider. */
export const stretchOf = (fileShape: number, shapeWhenTaken: number) => fileShape / shapeWhenTaken;

/** How many times deeper the room looks than in a photo from a phone's main camera. */
export const depthFactor = (lens: number) => NORMAL_LENS_MM / lens;

const angle = (tangent: number) => (2 * Math.atan(tangent) * 180) / Math.PI;

/** The scale on the caliper. Apart from the 3D, so the page can use it before three.js is there. */

/** What is engraved on the beam: 1.0 lies `trueWidth` from the fixed jaw, the marks run from `from` to `to`, the steel to `end`. */
export interface Rule { trueWidth: number; from: number; to: number; end: number }
/** For a 4:3 photo that is 300 units tall and is pulled to 1.2. */
export const PULL_RULE: Rule = { trueWidth: 400, from: 1, to: 1.2, end: 590 };
/** How far the tool reaches past the photo: the fixed jaw to the left, the slider to the right. */
export const REACH = { left: 60, right: 92, above: 84 };

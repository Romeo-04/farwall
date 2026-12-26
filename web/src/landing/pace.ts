/**
 * Keeps the 3D smooth on a slow machine. When frames come too late, it draws fewer pixels. When that does not
 * help, something else sets the pace, such as a browser that saves energy, and it goes back to the sharper picture.
 */

/** So many frames are looked at together, and a typical one may take this many milliseconds. */
const FRAMES = 40, IN_TIME = 25;
/** Each cut leaves this share of the density. It has to make a frame at least this much shorter. */
const CUT = 0.75, HELPS = 0.85;

export class Pace {
  private steps: number[] = [];
  /** How it was before the last cut, until it is known whether the cut helped. */
  private before = { typical: Infinity, density: 0 };
  private done = false;

  /** `density` is how many dots of the picture stand on one dot of the page. */
  constructor(public density: number) {}

  /** Takes the milliseconds since the last frame. Returns whether the density has changed. */
  next(step: number): boolean {
    if (this.done || this.steps.push(step) < FRAMES) return false;
    const { density, before } = this, typical = this.steps.sort((a, b) => a - b)[FRAMES / 2];
    this.steps = [];
    this.before = { typical: Infinity, density };
    if (typical > HELPS * before.typical) {
      this.density = before.density;
      this.done = true;
    } else if (typical > IN_TIME && density > 1) {
      this.before.typical = typical;
      this.density = Math.max(1, density * CUT);
    }
    return this.density !== density;
  }
}

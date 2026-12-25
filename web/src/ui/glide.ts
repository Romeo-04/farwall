/**
 * A number on its way to a goal. It slows down as it gets there, never goes past it, and takes a new
 * goal at any moment without a jolt, because it keeps its speed.
 */
export class Glide {
  at: number;
  private speed = 0;

  /** `rate` is how eager it is, per millisecond: at 0.012 most of the way takes a third of a second. `fine` counts as there. */
  constructor(public goal: number, private readonly rate = 0.012, private readonly fine = 0.01) { this.at = goal; }

  /** Moves on by some milliseconds. Returns whether there is still a way to go. */
  step(ms: number): boolean {
    const { rate } = this, gap = this.at - this.goal, push = this.speed + rate * gap, fade = Math.exp(-rate * ms);
    this.at = this.goal + (gap + push * ms) * fade;
    this.speed = (this.speed - rate * push * ms) * fade;
    if (Math.abs(this.at - this.goal) > this.fine || Math.abs(this.speed) > rate * this.fine) return true;
    this.jump();
    return false;
  }

  jump(to = this.goal) {
    this.goal = this.at = to;
    this.speed = 0;
  }
}

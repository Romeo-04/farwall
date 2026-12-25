import { describe, expect, test } from 'vitest';
import { Glide } from './glide.ts';

const run = (glide: Glide, ms: number, step = 16) => { for (let t = 0; t < ms; t += step) glide.step(step); };

describe('Glide', () => {
  test('gets there, and then stands still', () => {
    const glide = new Glide(0);
    glide.goal = 100;
    run(glide, 2000);
    expect(glide.at).toBe(100);
    expect(glide.step(16)).toBe(false);
  });

  test('never goes past its goal', () => {
    const glide = new Glide(0);
    glide.goal = 100;
    let last = 0;
    for (let i = 0; i < 100; i++) {
      glide.step(16);
      expect(glide.at).toBeGreaterThanOrEqual(last);
      expect(glide.at).toBeLessThanOrEqual(100);
      last = glide.at;
    }
  });

  test('takes a new goal in the middle without a jolt', () => {
    const glide = new Glide(0);
    glide.goal = 100;
    run(glide, 160);
    const before = glide.at;
    glide.step(1);
    const speed = glide.at - before, turned = glide.at;
    glide.goal = 0;
    glide.step(1);
    expect(glide.at - turned).toBeGreaterThan(speed * 0.8); // Still on its way for a moment.
    run(glide, 2000);
    expect(glide.at).toBe(0);
  });

  test('lands in the same place on a slow screen as on a fast one', () => {
    const slow = new Glide(0), fast = new Glide(0);
    slow.goal = fast.goal = 100;
    run(slow, 192, 48);
    run(fast, 192, 8);
    expect(slow.at).toBeCloseTo(fast.at, 6);
  });

  test('jumps when it is told to', () => {
    const glide = new Glide(0);
    glide.goal = 100;
    run(glide, 100);
    glide.jump(40);
    expect(glide.at).toBe(40);
    expect(glide.step(16)).toBe(false);
  });
});

import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { InferenceSession, Tensor, env } from 'onnxruntime-web/wasm';
import { beforeAll, describe, expect, it } from 'vitest';
import model from '../../../contract/model.json';
import shared from '../../../contract/reading-cases.json';
import { FRAME } from './geometry.ts';
import { type Ask, COLUMNS, LENS_CENTRE_MM, WHOLE, lookTwice } from './look.ts';

describe('the exported model in the browser runtime', () => {
  let ask: Ask;
  beforeAll(async () => {
    env.wasm.numThreads = 1;
    const session = await InferenceSession.create(new Uint8Array(readFileSync(resolve(import.meta.dirname, '../../../contract', model.file))));
    ask = async (picture) => (await session.run({ pictures: new Tensor('float32', picture, [1, FRAME.height, FRAME.width, 3]) })).rows.data as Float32Array;
  }, 30_000);

  for (const c of shared.cases) {
    it(`gives the same reading as Python: ${c.name}`, async () => {
      const data = Uint8ClampedArray.from(atob(c.rgba), (ch) => ch.charCodeAt(0)), looked: unknown[] = [];
      const answer = await lookTwice({ width: c.width, height: c.height, data }, ask, (part) => looked.push(part));
      expect(Math.abs(answer.lens / c.reading.lens_mm - 1)).toBeLessThan(0.01);
      expect(Math.abs(answer.trueShape / c.reading.true_shape - 1)).toBeLessThan(0.01);
      expect(Math.abs(answer.room - c.reading.room)).toBeLessThan(0.01);
      expect(looked.length).toBe(8);
      expect(looked[0]).toBe(WHOLE);
    }, 30_000);
  }
});

describe('what the page knows about the model', () => {
  it('has the same frame, columns and lens in the middle', () => {
    expect([FRAME.width, FRAME.height]).toEqual(model.frame);
    expect(LENS_CENTRE_MM).toBe(model.lens_centre_mm);
    for (const [name, column] of Object.entries(COLUMNS)) expect(model.outputs[column]).toBe(name);
  });
});

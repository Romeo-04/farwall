/** Opens and reads photos away from the page. It loads the reader once and sends nothing anywhere. */
import { InferenceSession, Tensor, env } from 'onnxruntime-web/wasm';
import runtimeAt from 'onnxruntime-web/ort-wasm-simd-threaded.wasm?url';
import weightsAt from '../../../contract/farwall.onnx?url';
import model from '../../../contract/model.json';
import { FRAME } from './geometry.ts';
import { type Ask, lookTwice } from './look.ts';
import { PhotoFault, openPhoto } from './photo.ts';
import type { News, Order } from './reader.ts';

/** Filled in by vite.config.ts. */
declare const RUNTIME_BYTES: number;

const tell = (news: News) => self.postMessage(news);
/** The newest photo asked for. Work on an older one stops at the next step. */
let newest = 0;

const stuck = (reason: unknown) => { console.warn('The reader did not load.', reason); tell({ kind: 'stuck' }); };

const reader = load();
reader.then(() => tell({ kind: 'ready' }), stuck);

self.onmessage = async ({ data: { id, file } }: MessageEvent<Order>) => {
  newest = id;
  try {
    const photo = await openPhoto(file);
    tell({ kind: 'opened', id, photo: { width: photo.width, height: photo.height, note: photo.note } });
    const ask = await reader;
    const answer = await lookTwice(photo.copy, (picture) => id === newest ? ask(picture) : new Promise(() => {}), (part) => tell({ kind: 'looking', id, part }));
    tell({ kind: 'answer', id, answer });
  } catch (reason) {
    if (reason instanceof PhotoFault) tell({ kind: 'fault', id, fault: reason.fault, width: reason.width, height: reason.height });
    else stuck(reason);
  }
};

async function load(): Promise<Ask> {
  const whole = RUNTIME_BYTES + model.bytes;
  let here = 0;
  const more = (bytes: number) => { here += bytes; tell({ kind: 'loading', share: Math.min(1, here / whole) }); };
  const [runtime, weights] = await Promise.all([download(runtimeAt, more), download(weightsAt, more)]);
  env.wasm.wasmBinary = runtime;
  env.wasm.numThreads = 1; // More would need special headers from the host, and a phone gains little.
  const session = await InferenceSession.create(weights, { executionProviders: ['wasm'] });
  return async (picture) => {
    const { rows } = await session.run({ pictures: new Tensor('float32', picture, [1, FRAME.height, FRAME.width, 3]) });
    return Array.from(rows.data as Float32Array);
  };
}

async function download(address: string, more: (bytes: number) => void): Promise<Uint8Array> {
  let answer = await fetch(address);
  if (!answer.ok) answer = await fetch(address, { cache: 'reload' }); // The browser may have kept an error from the last try.
  if (!answer.ok || !answer.body) throw new Error(`${answer.status} for ${address}`);
  const parts: Uint8Array[] = [], stream = answer.body.getReader();
  for (let next = await stream.read(); !next.done; next = await stream.read()) {
    parts.push(next.value);
    more(next.value.length);
  }
  return new Uint8Array(await new Blob(parts as BlobPart[]).arrayBuffer());
}

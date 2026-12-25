/**
 * The reader as the page sees it: hand over a file, hear what is looked at, get the answer.
 * The work happens in `reader.worker.ts`, so the page never stands still.
 */
import type { LensNote } from './lens-note.ts';
import type { Answer, Part } from './look.ts';
import { type Fault, PhotoFault } from './photo.ts';

export interface Opened { width: number; height: number; note: LensNote | null }

export type Order = { kind: 'read'; id: number; file: Blob };
export type News =
  | { kind: 'loading'; share: number }
  | { kind: 'ready' }
  | { kind: 'stuck' }
  | { kind: 'opened'; id: number; photo: Opened }
  | { kind: 'looking'; id: number; part: Part }
  | { kind: 'answer'; id: number; answer: Answer }
  | { kind: 'fault'; id: number; fault: Fault; width: number; height: number };

/** The reader itself could not be loaded. */
export class NoReader extends Error {}

export interface Watcher { opened(photo: Opened): void; looking(part: Part): void }
export interface Reader {
  /** Resolves once the reader is here, and rejects with `NoReader`. */
  ready: Promise<void>;
  /** A new photo takes the place of one that is still being read: that promise then never settles. */
  read(file: Blob, watch: Watcher): Promise<Answer>;
}

export function startReader(loading: (share: number) => void): Reader {
  const worker = new Worker(new URL('./reader.worker.ts', import.meta.url), { type: 'module' });
  let last = 0, watcher: Watcher | undefined, settle: { answer(answer: Answer): void; fail(reason: Error): void } | undefined;
  const ready = new Promise<void>((resolve, reject) => {
    const stuck = () => {
      worker.terminate();
      reject(new NoReader());
      settle?.fail(new NoReader());
    };
    worker.onerror = stuck;
    worker.onmessage = ({ data }: MessageEvent<News>) => {
      if (data.kind === 'loading') loading(data.share);
      if (data.kind === 'ready') resolve();
      if (data.kind === 'stuck') stuck();
      if (!('id' in data) || data.id !== last) return;
      if (data.kind === 'opened') watcher?.opened(data.photo);
      if (data.kind === 'looking') watcher?.looking(data.part);
      if (data.kind === 'answer') settle?.answer(data.answer);
      if (data.kind === 'fault') settle?.fail(new PhotoFault(data.fault, data.width, data.height));
    };
  });
  ready.catch(() => {}); // Whoever asks for a reading hears about it.
  return {
    ready,
    read(file, watch) {
      watcher = watch;
      const order: Order = { kind: 'read', id: ++last, file };
      return new Promise((answer, fail) => {
        settle = { answer, fail };
        worker.postMessage(order);
      });
    },
  };
}

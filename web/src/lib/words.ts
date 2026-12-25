/** Numbers in plain words. Used on both pages, so a lens has the same name everywhere. */
import { depthFactor } from './geometry.ts';

/** The camera most people would have to hold to take this photo. */
export function lensName(mm: number): string {
  if (mm < 15) return "a phone's 0.5x camera";
  if (mm < 22.5) return 'a wide lens';
  if (mm < 30) return "a phone's main camera";
  return 'a longer lens';
}

/** How deep the room looks, next to a photo from a phone's main camera. */
export function depthWords(mm: number): string {
  const times = depthFactor(mm);
  if (times >= 1.08) return `looks ${times.toFixed(1)} times as deep as in a normal phone photo`;
  if (times <= 0.92) return 'looks a little shallower than in a normal phone photo';
  return 'looks as deep as it usually does';
}

/** Everything is said about the whole number on the screen, so a reader who checks the sum gets the same answer. */
export function lensWords(mm: number): string {
  const lens = Math.round(mm);
  return `${lens} mm, ${lensName(lens)}. The room ${depthWords(lens)}.`;
}

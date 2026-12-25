/** The 3D part of the page. Loaded after the first paint, because three.js is most of the download. */
import type { Look } from '../scene/metal.ts';
import { FilmSet } from '../scene/set.ts';
import { Stage } from '../scene/stage.ts';
import type { Pose } from '../scene/story.ts';

export async function openStage(canvas: HTMLCanvasElement, look: Look, folder: string, first: () => Pose): Promise<Stage> {
  const [set] = await Promise.all([
    FilmSet.load(folder, look.ink),
    document.fonts.load(`640 20px ${look.font}`), // The numbers on the ring are painted with it.
  ]);
  const stage = new Stage(canvas, set, look);
  await stage.warmUp(first());
  return stage;
}

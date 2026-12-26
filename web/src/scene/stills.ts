/**
 * Draws one pose on an empty page, to look at it or to take a still of it. Only on the developer's own server.
 * `still('wall')` in the console returns the picture that the page shows where there is no 3D.
 */
import '@fontsource-variable/science-gothic/wdth.css';
import '../styles/tokens.css';
import { pillowsOver } from '../landing/marks.ts';
import { readLook } from './look.ts';
import { FilmSet } from './set.ts';
import { Stage } from './stage.ts';
import { type Box, CHAPTERS, type Chapter, type Layout, type Pose, poseOf } from './story.ts';

type Places = Layout['chapters'][number];
interface Still { size: [number, number]; chapter: Chapter; t: number; lens: number; boxes?: Places }

const NOWHERE: Box = { x: 0, y: -4000, width: 400, height: 300 };
/** The hero's view is wider than 26 mm, so that a box of any shape finds its part in it. See `.stage-wall .photo img`. */
const STILLS: Record<string, Still> = {
  wall: { size: [1600, 1346], chapter: 'wall', t: 0, lens: 19.896 },
  wide: { size: [800, 600], chapter: 'wall', t: 0, lens: 13 },
  set: { size: [1200, 900], chapter: 'set', t: 1, lens: 26, boxes: { print: NOWHERE } },
  long: { size: [1200, 900], chapter: 'rooms', t: 1, lens: 26, boxes: { print: NOWHERE } },
  pull: { size: [1200, 800], chapter: 'pull', t: 1, lens: 26, boxes: { print: { x: 138, y: 172, width: 800, height: 520 } } },
  close: { size: [1440, 900], chapter: 'close', t: 1, lens: 26 },
};

const canvas = document.querySelector('canvas')!;

async function start() {
  const look = readLook();
  await document.fonts.load(`600 20px ${look.font}`);
  const set = await FilmSet.load('/set/', look.ink);
  await set.sharpen('/set/');
  const stage = new Stage(canvas, set, look);
  const draw = (size: [number, number], density: number, { chapter, t, lens, boxes = {} }: Omit<Still, 'size'>, change?: Partial<Pose>) => {
    const [width, height] = size, chapters = CHAPTERS.map(() => boxes);
    const pose = { ...poseOf(chapter, t, lens, { width, height, chapters, reading: { lens: 26, low: 23, high: 29 } }), ...change };
    stage.resize(width, height, density);
    stage.draw(pose);
    return pose;
  };
  /** The page lays the pillows' outlines over the 3D. A still has to carry them itself, and thicker, because it is shown smaller. */
  const traced = ({ print, outline }: Pose) => {
    const flat = Object.assign(document.createElement('canvas'), { width: canvas.width, height: canvas.height }), pen = flat.getContext('2d')!;
    pen.drawImage(canvas, 0, 0);
    Object.assign(pen, { globalAlpha: outline, strokeStyle: look.ink, lineWidth: 4 * 2, lineJoin: 'round' });
    for (const { outline: path, at } of pillowsOver(print)) {
      const line = new Path2D();
      line.addPath(new Path2D(path), new DOMMatrix(at.map((value) => value * 2)));
      pen.stroke(line);
    }
    return flat;
  };
  Object.assign(window, {
    show: (chapter: Chapter, t: number, lens: number, boxes?: Places, change?: Partial<Pose>) =>
      draw([innerWidth, innerHeight], devicePixelRatio, { chapter, t, lens, boxes }, change),
    still: (name: string) => {
      const { size, ...rest } = STILLS[name];
      // Twice as large as needed. Making it smaller afterwards smooths the edges.
      return traced(draw(size, 2, rest)).toDataURL('image/png');
    },
    stills: Object.keys(STILLS), stage, ready: true,
  });
}

void start();

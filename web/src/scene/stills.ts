/** Draws one pose on an empty page, to look at it or to take a still of it. Only on the developer's own server. */
import '@fontsource-variable/science-gothic/wdth.css';
import type { Look } from './metal.ts';
import { FilmSet } from './set.ts';
import { Stage } from './stage.ts';
import { CHAPTERS, type Chapter, type Layout, type Pose, poseOf } from './story.ts';

const look: Look = { paper: '#E2DCEC', ink: '#2A1836', plum: '#4A2A5C', marigold: '#F2A516', sheet: '#F5F2F9', font: '"Science Gothic Variable"' };
const canvas = document.querySelector('canvas')!;

async function start() {
  await document.fonts.load(`600 20px ${look.font}`);
  const set = await FilmSet.load('/set/', look.ink);
  await set.sharpen('/set/');
  const stage = new Stage(canvas, set, look);
  Object.assign(window, {
    async show(chapter: Chapter, t: number, lens: number, boxes: Layout['chapters'][number] = {}, change: Partial<Pose> = {}) {
      const [width, height] = [innerWidth, innerHeight];
      stage.resize(width, height, devicePixelRatio);
      const chapters = CHAPTERS.map(() => boxes);
      stage.draw({ ...poseOf(chapter, t, lens, { width, height, chapters, reading: { lens: 26, low: 23, high: 29 } }), ...change });
    },
    stage, ready: true,
  });
}

void start();

/** The scale on the lens ring. Apart from the 3D, so the page can use it before three.js is there. */
import { LONGEST, WIDEST, clamp } from './story.ts';

/** The numbers on the ring. A visitor can turn it from 13 to 35 mm, but photos come from any lens. */
export const NUMBERS: readonly number[] = [10, 13, 16, 20, 26, 35, 50, 70];

/** Radians of ring per e-fold of lens, so equal steps of zoom are equal turns. */
const TURN = 2.05;
const MIDDLE = Math.sqrt(WIDEST * LONGEST);

/** How far around the ring a lens sits. */
export const angleOf = (lens: number) => TURN * Math.log(lens / MIDDLE);
export const lensAt = (angle: number, from = WIDEST, to = LONGEST) => clamp(MIDDLE * Math.exp(angle / TURN), from, to);

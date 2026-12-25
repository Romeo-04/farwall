/** The answer in words and numbers, on the sheet beside the photo. */
import model from '../../../contract/model.json';
import type { LensNote } from '../lib/lens-note.ts';
import { type Reading, numbersOf, opening, stretchHint, stretchWords, truthWords } from '../lib/reading.ts';

/** One of the photos on the wall, with what is known about it. */
export interface Example { id: string; lens: number; stretch: number; room: string; author: string; licence: string; source: string }

export interface Told { reading: Reading; note: LensNote | null; example: Example | undefined; seconds: number }

export class Sheet {
  constructor(private readonly root: HTMLElement) {}

  private slot(name: string) { return this.root.querySelector<HTMLElement>(`[data-say="${name}"]`)!; }

  /** A line of text. Nothing to say hides it. */
  private say(name: string, words: string) {
    const line = this.slot(name);
    line.hidden = words === '';
    line.textContent = words;
  }

  head(title: string, lead: string) {
    this.say('title', title);
    this.say('lead', lead);
  }

  /** Something is wrong with a new photo, while this answer stays. */
  trouble(words: string) {
    this.say('trouble', words);
    if (words) this.slot('trouble').scrollIntoView({ block: 'center' });
  }

  answer({ reading, note, example, seconds }: Told) {
    const { title, way } = opening(reading);
    this.head(title, way);
    this.say('truth', example ? truthWords(example) : '');
    this.say('stretch', reading.doubt ? '' : stretchWords(reading));
    this.say('hint', reading.doubt ? '' : stretchHint(reading));
    this.slot('numbers').replaceChildren(...numbersOf(reading, note).map(({ name, value, range }) => {
      const row = document.createElement('div'), answer = element('dd', value);
      if (range) answer.append(element('span', range));
      row.append(element('dt', name), answer);
      return row;
    }));
    const source = example ? ` This view was cut out of a 360° photo of ${example.room} by ${example.author}, Poly Haven, ${example.licence}.` : '';
    this.say('numbers-note', `The smaller numbers are ranges. They are set to hold the truth for ${model.range.share * 10} photos in 10. Read on this device in ${seconds.toFixed(1)} seconds.${source}`);
  }

  get title() { return this.slot('title'); }
}

function element(kind: string, words: string) {
  const made = document.createElement(kind);
  made.textContent = words;
  return made;
}

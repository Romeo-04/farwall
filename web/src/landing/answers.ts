/**
 * What the model says about the real photo on the landing page, and what is true. `ml/scripts/read_pictures.py` lets the
 * exported model read it and writes `contract/readings.json`. Vite puts the answers into the page, so they need no script.
 */
type Ranged = readonly number[];
interface Said { lens: Ranged; true_shape: Ranged; file_shape: number; stretch: Ranged; first_shape: number }
/** `model` is the checksum of the model that gave the answers. */
export interface Readings { model: string; examples: { kitchen: Said } }
interface Truth { id: string; lens: number; stretch: number }

const whole = (value: number) => String(Math.round(value)), two = (value: number) => value.toFixed(2);

function cellsOf({ lens, true_shape, file_shape, stretch }: Said, truth: Truth): Record<string, string> {
  const cell = ([value, low, high]: Ranged, say: (value: number) => string, unit = '') => `${say(value)}${unit} <span>${say(low)} to ${say(high)}</span>`;
  return {
    lens: cell(lens, whole, ' mm'),
    shape: cell(true_shape, two),
    file: two(file_shape),
    stretch: cell(stretch, two),
    truth: `The truth: ${whole(truth.lens)} mm, stretched to ${two(truth.stretch)} times its width.`,
  };
}

/** Fills every element that carries `data-answer`. */
export function withAnswers(html: string, { examples }: Readings, truths: readonly Truth[]): string {
  const cells = cellsOf(examples.kitchen, truths.find(({ id }) => id === 'kitchen')!);
  return html.replace(/(<\w+ [^>]*data-answer="(\w+)"[^>]*>)(?=<\/)/g, (open, _, name: string) => {
    if (!(name in cells)) throw new Error(`There is no answer called ${name}.`);
    return open + cells[name];
  });
}

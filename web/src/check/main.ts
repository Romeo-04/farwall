/**
 * The photo checker. A photo comes in, the reader looks at it twice, and the answer stands beside it.
 * All of it happens in this tab: the photo is not sent anywhere.
 */
import '../styles/check.css';
import { PLACES, type Part, WHOLE } from '../lib/look.ts';
import { PhotoFault } from '../lib/photo.ts';
import { type Opened, startReader } from '../lib/reader.ts';
import { type Words, faultWords, opening, readingOf, stretchWords } from '../lib/reading.ts';
import { passClicksOn } from '../ui/through.ts';
import { Easel } from './easel.ts';
import list from './examples.json';
import { openDoors } from './intake.ts';
import { ModelRoom } from './model-room.ts';
import { type Example, Sheet } from './sheet.ts';

/** `stuck`: the photo is here, but the reader could not be loaded. */
type State = 'empty' | 'reading' | 'answered' | 'stuck';

const one = <T extends HTMLElement = HTMLElement>(what: string) => document.querySelector<T>(what)!;
const calm = matchMedia('(prefers-reduced-motion: reduce)');
const main = one('#main'), aloud = one('[data-aloud]'), loading = one('[data-loading]');
const easel = new Easel(one('.wall'), calm), sheet = new Sheet(one('.sheet')), modelRoom = new ModelRoom(one('[data-model]'), calm);
const choosers = [...document.querySelectorAll<HTMLElement>('[data-choose]')];
const invite = { title: one('[data-invite="title"]'), way: one('[data-invite="way"]'), button: one('.invite [data-choose]') };
const welcome = { title: invite.title.textContent!, way: invite.way.textContent!, button: invite.button.dataset.choose! };
const titles: Record<State, string> = { empty: document.title, reading: 'Reading the photo | Farwall', stuck: 'Farwall', answered: '' };

/** Counts the photos that came in. Whatever belongs to an older one is dropped. */
let turn = 0;
/** The photo on the wall: which one it was, and whether its answer stands beside it. */
let hung: { turn: number; file: Blob; example?: Example } | undefined, told = false;
/** The address of a photo that is being opened and not on the wall yet. */
let coming = '';

// ---------------------------------------------------------------- the reader

let broken = false, loadWords = '', progress = () => {}, reader = start();

function start() {
  broken = false;
  const started = startReader((share) => {
    loading.textContent = loadWords = share < 1 ? `Loading the reader: ${Math.floor(share * 100)}%` : 'Starting the reader.';
    progress();
  });
  started.ready.then(async () => {
    loading.textContent = 'Ready.';
    await Promise.allSettled([openTools(), ...examples.map(fullPhoto)]);
    loading.textContent = 'Ready. You can switch off your internet now: it still works.';
  }, () => {
    broken = true;
    loading.textContent = 'The reader did not load. It tries again when you choose a photo.';
  });
  return started;
}

let tools: Promise<unknown> | undefined;
function openTools() { return tools ??= Promise.all([easel.open(), modelRoom.open('../set/')]); }

// ---------------------------------------------------------------- one photo, from the file to the answer

async function take(file: Blob, example?: Example, from?: HTMLElement) {
  const mine = ++turn, picture = new Image();
  let looks = 0, part: Part = WHOLE, began = 0, open: (photo: Opened) => void;
  const opened = new Promise<Opened>((resolve) => { open = resolve; });
  busy(true);
  void openTools();
  if (broken) reader = start();
  URL.revokeObjectURL(coming);
  picture.src = coming = URL.createObjectURL(file);

  // Until this photo hangs, the last one keeps the wall and the sheet.
  progress = () => {
    if (hung?.turn !== mine) return;
    if (looks > 0) easel.look(part);
    sheet.head('Reading the photo', looks === 0 ? loadWords : looks === 1 ? 'Looking at the whole photo.' : `Looking again, part ${looks - 1} of ${PLACES.length}.`);
  };
  const hang = (width: number, height: number) => go(() => {
    if (main.dataset.state === 'empty') history.pushState({ photo: true }, '');
    hung = { turn: mine, file, example };
    told = false;
    to('reading');
    easel.hang(coming, width, height);
    coming = '';
    sheet.trouble('');
    progress();
    sheet.title.focus({ preventScroll: true });
    aloud.textContent = 'Reading the photo.';
    busy(false);
  }, from);

  const answer = reader.read(file, {
    opened: (photo) => open(photo),
    looking(now) {
      began ||= performance.now();
      part = now;
      looks++;
      progress();
    },
  });
  try {
    await Promise.race([opened, answer]); // A file that is no photo ends here.
    const { width, height, note } = await opened;
    await picture.decode().catch(() => {}); // So the print does not hang empty.
    if (mine !== turn) return;
    await hang(width, height);
    const found = await answer, seconds = (performance.now() - began) / 1000;
    if (mine !== turn) return;
    const reading = readingOf(found, width / height), { title, way } = opening(reading);
    told = true;
    sheet.answer({ reading, note, example, seconds });
    titles.answered = `${reading.doubt ? 'A doubtful reading' : `${Math.round(reading.lens.value)} mm lens`} | Farwall`;
    to('answered');
    easel.answer(reading);
    modelRoom.show(reading);
    aloud.textContent = `${title} ${way} ${reading.doubt ? '' : stretchWords(reading)}`;
  } catch (reason) {
    if (mine !== turn) return;
    if (reason instanceof PhotoFault) return trouble(faultWords(reason.fault, reason.width, reason.height));
    if (hung?.turn !== mine) {
      try {
        await picture.decode();
      } catch {
        return trouble(faultWords('not a photo', 0, 0));
      }
      await hang(picture.naturalWidth, picture.naturalHeight);
    }
    sheet.head('The reader did not load.', 'Check your connection, then try again.');
    to('stuck');
  }
}

/** The new photo cannot be read. An answer that is on the screen stays. */
function trouble(about: Words) {
  busy(false);
  if (told || main.dataset.state === 'empty') return complain(about);
  void go(() => {
    to('empty');
    complain(about);
  });
}

function complain({ title, way }: Words) {
  if (main.dataset.state !== 'empty') return sheet.trouble(`${title} ${way}`);
  ask({ title, way, button: 'Choose another photo' });
  invite.title.focus({ preventScroll: true });
}

function ask({ title, way, button }: typeof welcome) {
  invite.title.textContent = title;
  invite.way.textContent = way;
  invite.button.textContent = invite.button.dataset.choose = button;
}

// ---------------------------------------------------------------- the page

function to(state: State) {
  main.dataset.state = state;
  document.title = titles[state];
}

/** Changes the layout. A photo that is on the page before and after moves from one place to the other. */
async function go(change: () => void, from?: HTMLElement, into?: HTMLElement) {
  const all = () => {
    change();
    scrollTo({ top: 0, behavior: 'instant' });
  };
  if (calm.matches || !('startViewTransition' in document)) return all();
  const name = (element: HTMLElement | undefined, is: string) => element?.style.setProperty('view-transition-name', is);
  name(from, 'print');
  const move = document.startViewTransition(() => {
    name(from, '');
    all();
    name(into, 'print');
  });
  move.ready.catch(() => {}); // The browser may skip the move, for example in a hidden tab.
  void move.finished.finally(() => name(into, ''));
  await move.updateCallbackDone;
}

passClicksOn();

let slow = 0;
/** Opening a large photo takes a moment. The buttons say so, but do not blink for a quick one. */
function busy(is: boolean) {
  clearTimeout(slow);
  const say = () => {
    for (const button of choosers) {
      button.style.minWidth = is ? `${button.offsetWidth}px` : ''; // A shorter word does not make it shrink.
      button.textContent = is ? 'Opening…' : button.dataset.choose!;
      button.ariaBusy = String(is);
    }
  };
  if (is) slow = window.setTimeout(say, 200);
  else say();
}

openDoors({
  take: (file) => void take(file),
  link: () => complain({ title: 'That was a link, not a photo.', way: 'Save the photo first, then choose the file. This page never fetches anything from the web.' }),
  over: (is) => main.classList.toggle('over', is),
});
one('[data-again]').addEventListener('click', () => void take(hung!.file, hung!.example));

// The three photos on the wall.
const examples: readonly Example[] = list, full = new Map<string, Promise<Blob>>();
const printOf = (example?: Example) => example && one(`[data-example="${example.id}"]`);

function fullPhoto({ id }: Example): Promise<Blob> {
  const photo = full.get(id) ?? fetch(`../examples/${id}.webp`).then((answer) => {
    if (!answer.ok) throw new Error(`${answer.status} for ${id}`);
    return answer.blob();
  });
  full.set(id, photo);
  photo.catch(() => full.delete(id)); // So the next click tries again.
  return photo;
}

for (const example of examples) {
  const print = printOf(example)!;
  print.addEventListener('click', async () => {
    const mine = ++turn;
    print.ariaBusy = 'true';
    try {
      const photo = await fullPhoto(example);
      if (mine === turn) void take(photo, example, print);
    } catch {
      if (mine === turn) complain({ title: 'This example did not load.', way: 'Check your connection, then try again.' });
    } finally {
      print.ariaBusy = null;
    }
  });
}

// Back returns to the wall, forward to the answer that was there.
history.scrollRestoration = 'manual';
if (history.state?.photo) history.replaceState(null, '');
addEventListener('popstate', ({ state }) => {
  const print = printOf(hung?.example);
  if (state?.photo && told) return void go(() => to('answered'), print);
  turn++;
  void go(() => {
    to('empty');
    ask(welcome);
    invite.title.focus({ preventScroll: true });
  }, undefined, print);
});
// By script, because a jump inside the page would count as a step in the history.
one('.skip').addEventListener('click', (event) => {
  event.preventDefault();
  (main.dataset.state === 'empty' ? invite.title : sheet.title).focus();
});

const copy = one('[data-copy]'), copyWords = copy.textContent, message = one('[data-message]');
let copied = 0;
copy.addEventListener('click', async () => {
  clearTimeout(copied);
  copy.style.minWidth = `${copy.offsetWidth}px`; // A shorter word does not make it shrink.
  try {
    await navigator.clipboard.writeText(message.textContent!);
    copy.textContent = 'Copied';
  } catch {
    getSelection()?.selectAllChildren(message);
    copy.textContent = 'Selected. Now copy it';
  }
  copied = window.setTimeout(() => { copy.textContent = copyWords; }, 2500);
});

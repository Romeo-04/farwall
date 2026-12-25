/** Every way a photo can come in: chosen, dropped or pasted. */

/** What was handed over. A link is not a photo, and this page fetches nothing. */
export type Brought = { file: File } | 'link' | null;

export function broughtBy(data: Pick<DataTransfer, 'files' | 'getData'> | null): Brought {
  if (!data) return null;
  const files = [...data.files], file = files.find((one) => one.type.startsWith('image/')) ?? files[0];
  if (file) return { file };
  const text = data.getData('text/uri-list') || data.getData('text/plain');
  return /^\s*(https?:|data:|www\.)\S+\s*$/i.test(text) ? 'link' : null;
}

export interface Doors { take(file: File): void; link(): void; over(is: boolean): void }

export function openDoors({ take, link, over }: Doors) {
  const input = document.querySelector<HTMLInputElement>('[data-file]')!;
  for (const button of document.querySelectorAll('[data-choose]')) button.addEventListener('click', () => input.click());
  input.addEventListener('change', () => {
    const [file] = input.files ?? [];
    input.value = ''; // So the same file can be chosen again.
    if (file) take(file);
  });

  const receive = (data: DataTransfer | null) => {
    const brought = broughtBy(data);
    if (brought === 'link') link();
    else if (brought) take(brought.file);
    return brought !== null;
  };
  const wanted = (event: DragEvent) => ['Files', 'text/uri-list'].some((kind) => event.dataTransfer?.types.includes(kind));
  document.addEventListener('dragover', (event) => {
    if (!wanted(event)) return;
    event.preventDefault();
    event.dataTransfer!.dropEffect = 'copy';
    over(true);
  });
  document.addEventListener('dragleave', (event) => { if (!event.relatedTarget) over(false); });
  document.addEventListener('drop', (event) => {
    if (!wanted(event)) return;
    event.preventDefault();
    over(false);
    receive(event.dataTransfer);
  });
  document.addEventListener('paste', (event) => { if (receive(event.clipboardData)) event.preventDefault(); });
}

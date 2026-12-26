# From a photo to an answer

The photo checker takes one photo, reads it twice with the model, and puts the answer beside it. All of
it happens in the visitor's browser, so the photo is never sent anywhere.

Status: matches the code at commit bc77d15

## Parts

**What are the parts, and which depends on which?**

```mermaid
flowchart LR
  intake["intake.ts<br/>chosen, dropped, pasted"] -->|"take(file)"| main["check/main.ts"]
  main -->|"read(file)"| reader["lib/reader.ts"]
  reader -->|"postMessage"| worker["lib/reader.worker.ts"]
  worker --> photo["lib/photo.ts<br/>openPhoto"]
  worker --> look["lib/look.ts<br/>lookTwice"]
  main --> words["lib/reading.ts<br/>readingOf"]
  main --> sheet["sheet.ts<br/>words and numbers"]
  main --> easel["easel.ts, model-room.ts<br/>the photo and the 3D"]
```

Notice: only the worker touches pixels and the model. Everything the page knows about a photo arrives as a few
numbers, so the page never stands still while the model works.

## Main path

**What happens when a visitor chooses a photo?**

```mermaid
sequenceDiagram
  actor V as Visitor
  participant M as check/main.ts
  participant R as reader.ts
  participant W as reader.worker.ts
  participant L as look.ts
  V->>M: a file
  M->>R: read(file, watcher)
  R->>W: {kind: read, id, file}
  W->>W: openPhoto(file)
  W-->>M: opened(width, height, note)
  M->>V: hang(): the photo moves onto the wall
  W->>L: lookTwice(copy, ask, looking)
  L-->>M: looking(part): the whole, then seven parts
  L-->>W: Answer
  W-->>M: answer
  M->>M: readingOf(answer, width / height)
  M->>V: sheet.answer, easel.answer, modelRoom.show
```

Notice: the photo hangs on the wall as soon as it is open, before the model has said anything. The wait
is spent watching the model look at one part after the other.

## When it fails

**What happens when the model cannot be downloaded?**

```mermaid
sequenceDiagram
  actor V as Visitor
  participant M as check/main.ts
  participant R as reader.ts
  participant W as reader.worker.ts
  W->>W: load(): a download fails
  W-->>R: {kind: stuck}
  R->>R: worker.terminate()
  R-->>M: ready rejects with NoReader
  M->>V: "It tries again when you choose a photo."
  V->>M: a file
  M->>R: startReader(), then read(file)
  R-->>M: NoReader again
  M->>V: the photo hangs, "The reader did not load."
  V->>M: Try again
  M->>R: startReader(), then read(hung.file)
```

Notice: a failed worker is thrown away and a new one is started, so nothing half loaded is ever used. The
photo stays on the wall, and the visitor does not have to find the file again.

Other failures are about the file. Each has a name in `Fault` (`lib/photo.ts`) and a sentence with a way on in
`faultWords` (`lib/reading.ts`):

| Fault | Noticed by | The page says |
|---|---|---|
| `empty` | the file's size | This file is empty. |
| `not a photo`, `heic`, `broken` | the browser cannot open it; the first bytes say which | what kind of file to choose instead |
| `tiny` | a side under 160 pixels | Open the large version of it. |
| `huge` | the size in the file's head, before anything is opened | Make it smaller first. |

A bad file never removes a good answer: `trouble` writes its line above the answer that is there.

**The page's own script does not come.** Then no button could do anything. A few lines in the page's head notice that and
take the class `live` away: the page says that it did not load completely, and shows one link, "Load the page again". The
link first asks for every file anew (`cache: 'reload'`), since a browser may keep an error as long as it would have kept
the file. `download` in the worker does the same.

## Types

**What does each step hand to the next?**

```mermaid
classDiagram
  class Photo {
    width, height
    note: LensNote | null
    copy: Picture
  }
  class Part {
    x, y, width, height
  }
  class Answer {
    lens, lensSpread
    trueShape, shapeSpread
    room
  }
  class Reading {
    lens: Ranged
    trueShape: Ranged
    stretch: Ranged
    verdict: Verdict
    doubt: Doubt | null
  }
  class Reader {
    ready: Promise
    read(file, watch) Answer
  }
  Photo ..> Part : naturalParts, cut
  Part ..> Answer : combine
  Answer ..> Reading : readingOf
  Reader ..> Answer : returns
```

Notice: `Answer` knows nothing about the file's shape. `Reading` is the first type in which file and model
meet, and the first that a visitor sees.

## Lifecycle

**Which states can the page be in?**

```mermaid
stateDiagram-v2
  [*] --> empty
  empty --> reading: a photo opens
  reading --> answered: the model has answered
  reading --> stuck: the reader did not load
  stuck --> reading: Try again
  answered --> reading: another photo
  reading --> empty: the next file is bad, or Back
  answered --> empty: Back
  stuck --> empty: Back
  empty --> answered: Forward
```

Notice: the state is one word in `main.dataset.state`, and the style sheet draws the page from it. A new photo
may come at any moment: `turn` counts them, and whatever belongs to an older one is dropped.

## Trace of one real request

The visitor clicks the example "kitchen": 1280 x 800 pixels, taken at 26 mm, then made 20% wider.
Values from the model whose checksum in `contract/model.json` starts with `7de544dd`.

| # | Where | Receives | Does | Returns |
|---|---|---|---|---|
| 1 | `check/main.ts:221` | a click on the small print | `fullPhoto` fetches the example from the site, or takes the copy that is already here | a `Blob` of 125,374 bytes |
| 2 | `check/main.ts:62` `take` | the `Blob` | gives it a number, starts opening the 3D tools, hands it to the reader | nothing yet |
| 3 | `lib/reader.ts:56` `read` | the `Blob` | posts `{kind: 'read', id: 1, file}` to the worker | a promise of an `Answer` |
| 4 | `lib/photo.ts:28` `openPhoto` | the `Blob` | reads the head for kind, size and the camera's note, opens the photo, squeezes it once | 1280 x 800, no note, a copy of 1024 x 640 |
| 5 | `lib/look.ts:86` in `lookTwice` | the copy | the whole photo and its mirror image go through the model: true shapes 1.27 and 1.25 | first guess **1.258** |
| 6 | `lib/look.ts:39` `naturalParts` | 1.258 | works out the parts that look natural if the guess is right | one of 1024 x 626 pixels, six of 635 x 388 |
| 7 | `lib/look.ts:68` `combine` | two rows and seven rows of numbers | averages them, surer ones count more | lens **31.0 mm**, true shape **1.257**, room 0.93 |
| 8 | `lib/reading.ts:41` `readingOf` | the answer, file shape 1.6 | takes the lean out (1.257 becomes 1.290), divides, makes the ranges | stretch **1.24** (1.05 to 1.47), verdict `wider`, since this photo's limit is 1.20 |
| 9 | `check/sheet.ts:33` `answer` | the reading | turns numbers into sentences | "The lens was about 31 mm, longer than a phone's main camera. Most likely between 24 and 40 mm." and "It looks about 24% wider than when it was taken." |

The truth is 26 mm and 1.20. Both lie inside the ranges, and the stretch is just large enough for a warning. Had the
model been a little less sure of this photo, the page would have said "No clear sign of stretching."

Underneath:

- `postMessage` does not copy the photo. A `Blob` is a handle, and the browser reads its bytes in the worker.
- `createImageBitmap` turns the photo upright and leaves its colours alone. The large picture is
  closed as soon as the 1,024-pixel copy exists (`photo.close()`). For 12 megapixels that took 0.4 seconds on
  a laptop.
- `ask` is ONNX Runtime compiled to WebAssembly, on one thread. Each call takes one picture and returns seven
  numbers. Between two calls the worker looks whether a newer photo has come in; then this one simply stops.
- `readingOf` runs on the page. It is a few lines of arithmetic.

Cost: nine runs of the model, about 2.2 billion multiplications, whatever the size of the photo. Opening grows
with the number of pixels. The first visit downloads the model (5 MB) and the runtime (15 MB, or 4 MB when the
host compresses it), then the 3D tools and the three examples (`openTools`, `fullPhoto`). After that nothing more is loaded,
and the page says that it works without internet from now on.

## Why this shape

- **Chosen:** a worker with a small message protocol (`Order`, `News`). A model run blocks its thread for more
  than 100 ms, and nine of them in a row on the page's own thread would freeze every animation.
- **Chosen:** three.js comes after the page. The first script is small and answers clicks at once. `openTools` loads
  the 3D when a photo comes in or the reader is ready, whichever is first. A photo hangs and is read without it.
- **Rejected:** several threads for the model. They need two special headers from the host, and not every host for
  plain files lets a site set them. Phones gain little from it.
- **Rejected:** a cancel message. The worker sees a newer `id` and stops by itself, so there is no state to keep
  in step.
- **Rejected:** a framework for the page. It has four states and one screen, and the style sheet already
  switches between them.
- This would change if the page had to compare several photos side by side. Then a list with its own state would
  pay for a library.

## Easy to get wrong

- `read` promises never settle when a newer photo replaces the old one. That is on purpose. Compare `turn`
  after every `await`.
- The browser may skip the move between two layouts, for example in a hidden tab. `go` changes the page first
  and treats the move as an extra.
- The first script may take from `web/src/scene/` only what stands in `rule.ts`. Any other import from there brings all of
  three.js with it.
- While the browser moves the photo from one layout to the next, it shows pictures of the page, and a click lands on
  them. `passClicksOn` (`ui/through.ts`) hands the click to what lies below.
- `createImageBitmap` must be told `colorSpaceConversion: 'none'`. Otherwise a photo with a wide colour
  profile gives other numbers than in Python.
- A screen reader hears the answer through `[data-aloud]`, not through the sheet, whose rows change one by one.

# Farwall as a whole

Farwall reads one photo of a room and says how wide the lens was and whether the photo was stretched
sideways. A Python package makes and tests the model; a website without a server runs it on the visitor's own
device.

Status: matches the code at commit bc77d15

## Parts

**What are the parts, and which depends on which?**

```mermaid
flowchart LR
  photos[("ml/data<br/>photos, not in git")] --> ml["ml/farwall<br/>practice, training, export"]
  ml -->|"export.main"| contract["contract/<br/>farwall.onnx, model.json,<br/>worked examples"]
  contract --> exam["ml/scripts/evaluate.py<br/>the final test"]
  photos --> exam
  exam --> results["ml/results/page.json"]
  scene["scene/<br/>the baked 3D room"] --> landing
  contract --> check["web/src/check<br/>the photo checker"]
  contract --> landing["web/src/landing<br/>the 3D page"]
  results --> landing
```

Notice: the two halves never call each other. Everything that passes between them is a file in
`contract/` or `ml/results/`.

| Folder | What it holds | More |
|---|---|---|
| `ml/farwall/` | The model: practice pictures, training, two looks, scores, export | [How the model is made and tested](training-and-testing.md) |
| `ml/scripts/` | Everything run by hand: downloads, the hand check, the final test, the free tools, the tables in the documents | [Data card](../data-card.md), [evaluation](../evaluation.md) |
| `contract/` | What both halves must agree on: the model, its description, and examples with the right answers | below |
| `web/src/lib/` | The browser's half of the model: open a photo, look twice, find the words | [From a photo to an answer](checker.md) |
| `web/src/check/` | The photo checker | [From a photo to an answer](checker.md) |
| `web/src/landing/`, `web/src/scene/` | The landing page and its 3D scene | [The story on the landing page](landing-page.md) |
| `web/checks/` | Uses the built site the way a visitor does, in a real browser | [Plan](../plan.md) |
| `scene/` | The Blender scripts that built the room and painted its light | `scene/README.md` |

## Where it runs

**Where does each part run, and what crosses the network?**

```mermaid
flowchart TB
  subgraph dev["A developer's computer"]
    direction LR
    train["farwall.train"] --> export["farwall.export"] --> build["npm run build"]
  end
  subgraph host["Any host for plain files"]
    dist[("web/dist")]
  end
  subgraph visitor["The visitor's browser"]
    direction LR
    page["check/main.ts"] -->|"postMessage(file)"| worker["reader.worker.ts"]
  end
  dev -->|"copied once per release"| host
  host -->|"pages, model, runtime"| visitor
```

Notice: one arrow enters the browser and none leaves it. The photo has no way out: there is no
server to send it to, and two rules make the browser itself refuse every address but the site's own: one inside
the built pages (`onlyOurOwn` in `web/vite.config.ts`), one that the host sends along with the worker
(`web/public/_headers`).

## Main path

**What happens between "Choose a photo" and the answer?**

```mermaid
sequenceDiagram
  actor V as Visitor
  participant P as check/main.ts
  participant W as reader.worker.ts
  participant M as farwall.onnx
  V->>P: a photo
  P->>W: read(file)
  W->>W: openPhoto(file)
  W-->>P: opened: size and the camera's note
  P-->>V: the photo hangs on the wall
  W->>M: the whole photo and its mirror image
  W->>M: seven parts, cut by the first answer
  W-->>P: answer: lens, true shape, how sure
  P->>P: readingOf(answer, file shape)
  P-->>V: the sentence, the ranges, the model room
```

Notice: the shape of the file joins only at the last step, after the model has finished. That is why a
stretched copy of a photo gets the same lens.

## What holds the two halves together

The same steps exist twice, in Python for the test and in TypeScript for the visitor. Each pair must pass the
same file of worked examples, so neither can drift away unnoticed.

| Step | Python | Browser | Shared examples |
|---|---|---|---|
| Angles, lens, true shape | `geometry.py` | `geometry.ts` | `geometry-cases.json` |
| The camera's note in a file | `lensnote.py` | `lens-note.ts` | `lens-note-cases.json`, `photo-with-note.jpg` |
| Squeezing pixels | `geometry.squeeze` | `squeeze.ts` | `squeeze-cases.json`, equal to the byte |
| Two looks, one answer | `reading.py` | `look.ts` | `look-cases.json` |
| Ranges and verdict | `reading.settle` | `readingOf` in `reading.ts` | `reading-cases.json` |
| The whole way, real photos | `read_pictures.py` | the built site | `readings.json`, within 1% |

**Who writes these files?** `farwall.export` writes the model, `model.json` and `reading-cases.json`.
`make_contract.py` writes `squeeze-cases.json`, `look-cases.json` and `photo-with-note.jpg`. `read_pictures.py` writes
`readings.json`. A person typed `geometry-cases.json` and `lens-note-cases.json` from published tables.

## Why this shape

- **Chosen:** plain files, no server. The promise "your photo stays on your device" is then a fact about the
  architecture and not a policy, and the site costs nothing to run.
- **Rejected:** a server with a larger model. It would read better, but it would have to receive people's
  photos, and it would need an owner who pays for it and keeps it safe.
- **Rejected:** one language for everything. Training needs Python and a visitor's browser does not run it.
  Two short versions with shared examples cost less than a Python runtime in the page.
- This would change if the model needed more than about 10 MB. Then most phones would wait too long, and a
  server would be the smaller evil.

## Easy to get wrong

- An export is more than one file. The landing page shows what the model says about a photo of a kitchen
  (`read_pictures.py`) and how well it did in the final test. The build stops when either comes from another model
  (`ofModel` in `web/src/landing/results.ts`).
- Only scripts write to `ml/results/`: the final test, the count of the photos, the list of test photos and the log of
  tries. Practice results go to `ml/runs/practice/`, never there.
- Relative addresses (`base: './'`) let the built site run from a subfolder. Do not write `/set/…` in a script.
- A worked example is right by definition. When a test against one fails, the code is wrong, unless the method itself
  was changed on purpose.

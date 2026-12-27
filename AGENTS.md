# Farwall: working agreement

Farwall reads a room photo and says how wide the lens was and whether the photo was stretched
sideways. It runs in the browser. The photo never leaves the device.

## Map

| Path | What it holds |
|---|---|
| `docs/` | Goal, architecture, methods, plan, evaluation, data card, model card, decisions |
| `ml/farwall/` | The Python package that trains, tests and exports the model |
| `ml/scripts/` | What is run by hand: downloads, the final test, the tables in the documents |
| `ml/results/` | What the scripts found. The site and the documents take their numbers from here |
| `web/` | The site: the 3D landing page and the photo checker |
| `web/checks/` | Uses the built site as a visitor does, in a real browser |
| `contract/` | The exported model, its description, and worked examples that both `ml/` and `web/` must get right |
| `scene/` | The Blender scripts that build the 3D room |

## Words

Use these words in code, docs and on screen. One word for one thing.

- **Lens**: 35 mm-equivalent focal length in mm. 13 is a phone's 0.5x camera, 26 its main camera.
- **View**: how much the photo shows, as an angle across and an angle up-down.
- **True shape**: width divided by height when the photo was taken.
- **File shape**: width divided by height of the file.
- **Stretch**: file shape divided by true shape. 1.00 is untouched, 1.20 is 20% wider.
- **Depth factor**: 26 divided by the lens. How many times deeper the room looks than in a normal
  phone photo.
- **Reading**: the model's answer for one photo: lens and stretch, each with a range.

## Rules

- A fact has one owner. The formulas live in `ml/farwall/geometry.py` and `web/src/lib/geometry.ts`,
  and both must pass `contract/geometry-cases.json`.
- Test photos come from photographers that are not in the training set. Never tune on them.
- Every number on the site comes from a file written by a script. Do not type results by hand. The tables in the
  README, the evaluation and the model card are written by `ml/scripts/write_tables.py`.
- After an export, run what the README lists under "A new model". The build stops when results belong to another
  model.
- Photos and training runs stay in `ml/data/` and `ml/runs/`, which git ignores.
- On screen, describe the lens. Never accuse the person who took the photo.
- A change to a screen follows `DESIGN.md`.

## Commands

```sh
# model
ml/.venv/Scripts/python -m pytest ml/tests
# site
cd web && npm run dev
cd web && npm test
cd web && npm run build
cd web && npm run check:page   # after a build: uses the site as a visitor does
cd web && npm run stills       # after a change to the 3D room: draws the still pictures again
```

## Work process

The process is the owner's `agent-workflow` kit, which is kept outside this repository.

- Build with `BUILD-WORKFLOW.md`, change screens with `DESIGN-WORKFLOW.md`, ship with `WORKFLOW.md`.
- The repository is `Romeo-04/farwall` on GitHub, and it is public. The main branch is `main`.
- One unit of work has one issue, one branch and one pull request. The pull request names its issue.
- Each agent gets a brief and a worktree of its own. Check its report against its branch.
- One logical change per commit, with its tests and docs, and the checks passing. Stage by path. Prefixes: `feat:`,
  `fix:`, `perf:`, `test:`, `docs:`, `chore:`. No AI attribution in a commit or a pull request.
- A change to a screen carries screenshots from `docs/screenshots/`, linked by full commit hash.
- Run narrow checks while working. After the last edit, run the Python tests, `npm test`, `npm run build` and
  `npm run check:page` once.
- Push branches by name, never with `--all` or `--mirror`. Never force-push. Merge only what the owner has reviewed.

## Authority

Follow `AUTHORITY.md`. For this project:

- Act without asking: edit files here, run tests, train, download openly licensed data into
  `ml/data/`, commit locally.
- Ask first: create a remote, push, deploy, publish the model or the data, add an outside service,
  delete a dataset or a training run. Jhezra approves.
- Never: commit photos of real people or rooms from the test set, send a visitor's photo anywhere,
  state a result that no script produced.
- Private data lives in: `ml/data/`, ignored by git.
- Source of truth for results: `ml/results/`.

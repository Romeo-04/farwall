# Farwall

*Is this room smaller than it looks?*

![The landing page: a photo of a small hotel room, with the lens that took it](docs/screenshots/landing-1400.webp)

A phone's 0.5x camera makes a room look twice as deep as its main camera does. Pulling the photo wider makes the
room look bigger still. Farwall reads both from the photo itself: how wide the lens was, and whether the photo was
stretched sideways. It runs in the browser, and the photo never leaves the device.

On photos by people it never learned from, Farwall met three of its six targets. It just missed those for the lens and
for the range it gives with every answer, and clearly missed the one for the stretch. Two free tools from research read
the lens more exactly, and each is more than twenty times larger. But neither can tell a stretched photo from an untouched
one. Shown one of each, Farwall picks the right one four times out of five.

<!-- table: targets -->

| # | Check | Target | Result |  |
| --- | --- | --- | --- | --- |
| M1 | Typical miss of the lens | 10% or less | 10.6% (9.3% to 13.8%) | **missed** |
| M1b | The same, averaged over four kinds of lens | 12% or less | 11.2% (9.5% to 16.8%) | met |
| M2 | Very wide photos ranked above the rest | 0.95 or more | 0.968 (0.929 to 0.995) | met |
| M3 | Photos widened by 20% ranked above untouched ones | 0.85 or more | 0.802 (0.782 to 0.825) | **missed** |
| M4 | The stated 80% range holds the true lens | 72% to 88% | 71.9% (64.4% to 79.1%) | **missed** |
| M5 | Size of the model file | 10 MB or less | 5.0 MB | met |

<!-- end -->

[How good Farwall is](docs/evaluation.md) has the test, the free tools beside it, and where Farwall fails.

## Try it

Needs [Node](https://nodejs.org) 22 or newer.

```sh
cd web
npm install
npm run dev        # then open http://localhost:5190
```

There is nothing else to set up: the model is in this repository, and there is no server behind the page.

![The photo checker's answer for a kitchen photo that was made 20% wider](docs/screenshots/checker-answer-1400.webp)

This photo was taken at 26 mm and then made 20% wider. Farwall did not know that.

## How it works

![Which parts of the photo the model looks at](docs/screenshots/read-1400.webp)

1. **Squeeze.** Every photo is pressed into the same small frame. A photo and a stretched copy of it become the same
   picture there, so the model must give both the same answer.
2. **Look twice.** The model says what the photo looked like when it was taken: the lens, and its true shape. Then it
   looks again at seven parts, cut so that a pillow should look like a pillow.
3. **Compare.** Only now does the shape of the file count. If it is wider than the true shape, somebody pulled it.

Straight lines cannot give a stretch away: in a level photo they all stay straight. Only things of a known form can,
such as a lampshade or a round mirror. That is why this needs a model that has seen many rooms.
[How Farwall reads a photo](docs/methods.md) explains every step, from the first formula to the sentence on the screen.

## Where things are

| Folder | What it holds |
|---|---|
| `web/` | The site: the 3D landing page and the photo checker |
| `ml/` | The Python package that fetches photos, trains, tests and exports the model |
| `contract/` | The exported model, and worked examples that Python and the browser must both get right |
| `scene/` | The scripts that build the 3D room |
| `docs/` | Everything written down |

| To find out | Read |
|---|---|
| What this is for, and what counts as success | [Goal and approach](docs/goal-and-approach.md) |
| How it is built | [Overview](docs/architecture/overview.md), then [training and testing](docs/architecture/training-and-testing.md), [the photo checker](docs/architecture/checker.md) and [the landing page](docs/architecture/landing-page.md) |
| How the method works | [Methods](docs/methods.md) |
| How good it is, and what was tried | [Evaluation](docs/evaluation.md) |
| What the model may be used for | [Model card](docs/model-card.md) |
| Which photos it learned from | [Data card](docs/data-card.md) |
| Why it is built this way | [Decisions](docs/decisions/) |
| In which order it was built | [Plan](docs/plan.md) |
| How to put it online | [Going online](docs/going-online.md) |
| How it should look and speak | [Design](DESIGN.md) and [Product](PRODUCT.md) |
| Whose work it stands on | [Credits](CREDITS.md) |

## Working on it

**The site.** In `web/`:

```sh
npm test                 # the formulas, the words, the drawing sums
npm run build            # writes dist/, which any web host can serve
npm run check:page       # after a build: uses the site in a real browser as a visitor does. Needs Chrome
```

**The model.** Needs Python 3.12 and [uv](https://docs.astral.sh/uv/). In `ml/`:

```sh
uv venv --python 3.12
uv pip install -r pyproject.toml --extra test
.venv/Scripts/python -m pytest      # .venv/bin/python on a Mac or on Linux
```

Reading photos and the tests need no more than that. Training needs a graphics card, and on Windows a PyTorch that can
use it:

```sh
uv pip install --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/cu130 "torch==2.9.1+cu130" "torchvision==0.24.1+cu130"
```

[The data card](docs/data-card.md) has the commands that fetch the photos, and
[training and testing](docs/architecture/training-and-testing.md) those that train.

**A new model.** The page shows what the model said about its pictures, so an export is more than one file. In `ml/`:

```sh
python -m farwall.export --data data --run runs/09   # the model and its worked examples, into contract/
python scripts/read_pictures.py                      # what it says about the pictures on the site
python -m pytest                                     # and in web/: npm test, npm run build, npm run check:page
```

Then the new model needs a final test of its own, with new test photos: these ones have been seen.
[The evaluation](docs/evaluation.md) has the steps. Until it is done, the build of the site stops, because its results
would belong to another model.

## What it cannot do

- Tell how big a room is. One photo does not hold that.
- Say that somebody cheated. A wide lens is often the only way to get a small room into one picture.
- See other edits, such as removed walls or added furniture.
- Vouch for photos in listings: it was never tested on any.

## Licence

The code is under the [MIT licence](LICENSE). The photos that the model learned from are not in this repository. The
[model card](docs/model-card.md) says what is unclear about the licence of the model itself.

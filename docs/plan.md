# Plan

What gets built, in which order, and how each step proves that it works. The goal and the targets are in
`goal-and-approach.md`. The reasons behind the big choices are in `decisions/`.

## How the work is cut

- **The riskiest step comes first.** Nobody had shown that a small model can notice a stretched room photo.
  If it could not, the project had to become something else, so this was tried before any page was drawn.
- **Each step works on its own** and has a check that can fail. The next one starts when the check passes.
- **The measuring stick comes before the measuring.** The targets, the test photos and the scoring script
  were fixed before the final model existed.

## The steps

| # | Step | Check | Waits for | State |
|---|---|---|---|---|
| 1 | Goal, targets, three ways to build it | Each target has a number and can be missed | | Done |
| 2 | The formulas: lens, view, true shape, stretch | They give the angles in published lens tables | 1 | Done |
| 3 | Photos with open licences, sorted by photographer | No person is in both the practice and the test photos | 1 | Done |
| 4 | **Can a small model see a stretch at all?** Practice pictures, network, training | Clearly better than a coin flip on photographers it never saw. If not: stop, and put a page around a free tool | 2, 3 | Done |
| 5 | The same squeeze and the same formulas in the browser | Both languages pass the same worked examples | 2 | Done |
| 6 | The room: a 3D hotel room with its light painted in | It looks like a photo, and its lens is known exactly | 1 | Done |
| 7 | The landing page: one scene that acts out the story, and a plain version | Readable before the 3D loads and without it (P4) | 6 | Done |
| 8 | Look twice: a second look at parts that should look natural | Finds more stretched validation photos than one look | 4 | Done |
| 9 | Export: one file for Python and the browser | 10 MB or less (M5), answers within 1% (M6) | 5, 8 | Done |
| 10 | The photo checker | A photo leaves no trace on the network (P1), every bad file gets a clear message (P2), it works by keyboard, touch and with reduced motion (P3) | 7, 9 | Done |
| 11 | An exam without a hole: photos of real size, really widened | A model that only reads traces of the pixel grid gains nothing | 8 | Done |
| 12 | The test photos, looked at one by one | Chosen before any result exists, at most three per photographer | 3 | Done |
| 13 | The final test as one script, for Farwall and the free tools | Every tool gets the very same files | 11, 12 | Done |
| 14 | The final model: longer practice, taught by a larger network | Better than the last model on validation photos, or the last one stays | 11 | Done |
| 15 | The final test, **once** | M1 to M4. A missed target is written down as missed | 13, 14 | Done. M1, M3 and M4 were missed |
| 16 | The results on the landing page, each photo a dot | Every number comes from `ml/results/` | 15 | Done |
| 17 | A last look at everything: both pages, both sizes, attempts to break them | No open defect that a visitor would notice | 16 | Done |
| 18 | Online | A yes from the owner. `going-online.md` lists the steps | 17 | Not started, on purpose |

## What went differently

A plan that never changed was not looked at. These are the places where the work said something else.

- **Step 8 was not planned.** One look at the whole photo stopped getting better early. Looking again at parts
  that should look natural found more stretches, and needed no new network.
- **Step 11 was not planned either.** The first scores for stretched photos were too good. The model had been
  reading traces of the pixel grid. `methods.md` tells the story. The honest score was lower, and the numbers
  measured before it were thrown away.
- **Target M1b was added** before the final test. Half of the test photos come from the main camera of a phone,
  so a tool that always says "26 mm" would have passed M1.
- **A larger network was tried and dropped.** It scored no better and would have needed four to five times the
  work in a browser. Now a large network teaches the small one instead, and stays at home.
- **The teacher did not do what it was brought in for.** The small network finds no more stretches than before. Its lens
  got better, so it is in use all the same.
- **Validation promised more than the test kept**, above all for the lens. One photographer had taken more than a third of
  the validation photos. The log of tries now also has a column that counts three photos of each photographer at most, as
  the test does. The test itself was not run again.
- **Step 5 had to be done twice.** The browser's squeeze was *nearly* the same as Python's at first. That was not
  good enough: one step of brightness in a few pixels could move a cut by a pixel, and the answer with it. Now
  the bytes are equal.

## What comes after

Ideas that were left out on purpose, the most useful first.

1. Better validation photos, then a new model, then new test photos. `evaluation.md` has the list under "What might come
   next".
2. A test with photos from real listings. The test photos come from people who share pictures, not from
   people who rent out rooms.
3. Several photos of one place side by side. If one of them was taken with another lens, that says more than
   any single photo.
4. A sharper second look: a larger network for the one middle part that says most, if a browser can carry it.
5. Cutting off plain borders before the reading.
6. Other languages on the page.

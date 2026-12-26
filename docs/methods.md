# How Farwall reads a photo

This page explains the method from the first formula to the sentence on the screen, and why each step is
there. The words are those of `AGENTS.md`. What it scored is in `evaluation.md`.

## What a photo holds

Forget pixels for a moment. A photo is a window with the camera's eye behind it. What it shows is
described by two angles: from the middle to the side edge, and from the middle to the upper edge. Their
tangents are `tan_x` and `tan_y`. Everything Farwall says follows from these two numbers and the shape
of the file.

| | Formula | A phone's 0.5x camera | Its main camera |
|---|---|---|---|
| Lens | `43.27 / (2 · √(tan_x² + tan_y²))` | 13 mm | 26 mm |
| View across | `2 · atan(tan_x)` | 106° | 67° |
| True shape | `tan_x / tan_y` | 1.33 | 1.33 |
| Depth factor | `26 / lens` | 2.0 | 1.0 |
| Stretch | `file shape / true shape` | | |

43.27 is the diagonal of a 36 x 24 mm film frame. That is what "mm" means on every phone and camera
today. The size of the file is in none of these formulas, so stretching a file changes the last line and
nothing else.

The code is `ml/farwall/geometry.py` and `web/src/lib/geometry.ts`. Both must pass
`contract/geometry-cases.json`.

## Why nobody notices

A point of the room at `X` to the side, `Y` up and `Z` ahead lands on the photo at `x = f·X/Z` and
`y = f·Y/Z`, where `f` is the lens.

**One photo, two rooms.** Make the room `k` times as deep and the lens `k` times as long. Then
`x = (k·f)·X/(k·Z)`, which is `f·X/Z` again. Every point stays where it was. A 13 mm photo of a room 3.4 m
deep is, dot for dot, a 26 mm photo of a room 6.8 m deep. People know what a 26 mm photo looks like,
because their phone takes them all day. So they see the deep room.

**A stretch that keeps every line straight.** Widen a level photo by `s`. Then `x = s·f·X/Z` and
`y = f·Y/Z`. Call the lens `s·f` and divide every height by `s`, and both are ordinary formulas again. So
the stretched photo is exactly an untouched photo of a room that is `s` times lower, taken with a longer
lens. The walls are still straight, the corners still square, and the lines still meet in one point.

This has a hard consequence: **a tool that checks lines and corners cannot find a stretch in a level photo.
There is nothing wrong with the lines.** Only things of a known form can tell: a pillow, a lampshade, a
chair, a round mirror that became an oval. That is a question about furniture, and the reason for
training a model on it.

(If the camera looks up or down, upright lines lean, and a stretch does leave a small error in them. Most
photos of rooms are close to level.)

The same goes for the lens when the camera looks straight at a wall, as on the landing page. When it looks
into a corner, the right angle between two walls fixes the lens. Without such a corner, again only
the furniture can say.

## Squeeze first, ask later

Every photo is squeezed into one small frame of 288 x 224 pixels before the model sees it, however wide or
tall it was. The model is asked what the photo looked like *when it was taken*: the lens and the true
shape.

![A widened photo, squeezed into the frame that the model sees](screenshots/squeeze-1400.webp)

A photo and a stretched copy of it become the same picture in this frame. So the model must give both the
same answer. Only afterwards is the answer compared with the shape of the file, and the difference is the
stretch. This holds by construction. No training was needed for it, and no training can break it.

The other way would be to show the model stretched files and teach it to call them out. Then it could
learn shortcuts, such as "files with this shape were often stretched".

## The network

A small picture network (MobileNetV4, trained on ordinary photos by its authors) and a head of two layers.
The head keeps the grid of places in the picture instead of averaging it away, because *where* a lamp or an
edge sits is most of the evidence. The code is `ml/farwall/model.py`.

It returns seven numbers for one squeezed picture: lens, true shape, how sure it is of each, how far the
camera looked up, how far it leaned, and whether this is a room at all. The two about the camera's
direction are on no screen. They are there because a network that must also learn them learns the other two
better.

Lens and shape are learned on a log scale, where twice as long and half as long are equally far. For each
the model also states a spread, and it is scored by `|error| / spread + log(spread)`. A small spread pays
off when it is right and costs a lot when it is wrong. So it learns to say how far off it may be.

## Where exact answers come from

No collection of room photos with known lens and known stretch exists. The practice pictures come from four
sources, each good at something else. `data-card.md` counts them.

| Source | What is known | What it teaches |
|---|---|---|
| 360° photos | Everything: a view with any lens in any direction can be cut out of them | Lens, shape and direction, exact, but from few places |
| Photos whose camera noted the lens | Lens and shape. A cut from one acts as a longer lens | Real cameras in real rooms |
| Other photos of rooms | The shape, because hardly anyone stretches photos | What furniture looks like when nobody touched it |
| Photos of other things | That it is no room | When to say so |

Each practice picture is a random part of a photo, squeezed into the frame. Because Farwall looks at every
photo twice (see below), there are two kinds. For the first look, the part has any shape between 1:2 and 2:1.
For the second, its shape is close to the frame's own, so the furniture in it looks nearly natural. Light,
contrast, colour, noise and compression change by chance, so that none of them can be used as a hint.

### The shortcut that had to go

The first versions looked far too good. The reason is worth knowing for anyone who trains on small photos.

A photo's own pixels are square. Compression works in blocks of 8 by 8 of them, and shrinking leaves
patterns. Squeeze a photo of 512 pixels into the frame, and traces of those squares survive. They
have become a little wider or narrower, and by exactly how much the photo was squeezed. A model can read
the true shape off these traces **without looking at the room**. In a photo that somebody really stretched,
the traces belong to the stretched file, and they tell a lie. In a photo of a normal size they are too fine
to survive.

The exam had the same hole at first: its "stretched" photos were only cut, never resized. Two changes
closed it.

- Every practice picture is saved at a random size and random proportions before it goes into the
  frame, as if somebody had stretched it (`data.file_size`). The traces now say nothing. A test fails if
  they ever do again.
- Every exam uses photos with a longest side of 1,024 pixels or more, which are really widened, the way a
  photo program does it (`exam.stretched`).

For the model of that day, the score for finding a stretch fell from 0.855 to 0.780. The second number was
the true one.

## Look twice

![Which parts of the photo the model looks at](screenshots/read-1400.webp)

Judging a pillow is easiest when it looks natural. In the frame it usually does not, because the frame
squeezed it. So the model looks at each photo twice (`ml/farwall/reading.py`, `web/src/lib/look.ts`).

1. **The whole photo**, and its mirror image. This gives a first guess of the true shape.
2. **Seven parts**, cut so that they come out natural in the frame *if the first guess is right*: the
   largest such part and six smaller ones. What still looks off in them is the error of the first guess.
   Each part shows other furniture.

All nine answers are averaged, and surer ones count for more. The file's own shape plays no part in either
look, so everything said above still holds. A part from the side of a photo has no lens of its own, so the
lens comes from the first look and the middle part.

`evaluation.md` compares one look at the whole photo, the same with its mirror image, and the whole method.

## A large network teaches the small one

The small network has to fit into a web page. That limits what it can learn about pillows and chairs. So a network
ten times as large (DINOv2, trained by its authors on ordinary photos) learned the same thing first, and only the harder
half of it: the true shape, on pictures made for the second look. It is far too large for a visitor's phone. Its
work is done when the training is done (`ml/farwall/teacher.py`).

Why learn from another network when the right answers are known? Because one right answer is a rough lesson. Two
photos can look alike and still have been taken with different shapes, and a learner can only be confused by such a
pair. The large network has seen thousands of them and answers with what the picture itself shows.

- For pictures made for the second look, the small network's shape follows the teacher's answer.
- How sure it says it is still follows the truth. Otherwise it would learn to be as sure as its teacher sounds.
- The lens, and everything about the first look, is learned from the right answers alone. The teacher is not asked.

**It did not do what it was meant to do.** The small network finds stretches no better than before its lessons, although
the teacher finds clearly more of them. What improved was the lens, and that may also come from the longer practice.
This network is in use because it scored best on the validation photos, not because the idea worked. `evaluation.md` has
the scores of both under "What was tried".

## Take the lean out

Someone who is unsure guesses close to the usual. So does a model: when the true shape changes by 10%, its
answer moves by less than that. Alone, that is the sensible thing to do. Beside a file it is harmful: every
unusually wide photo would look a little stretched.

The size of this lean is measured on untouched validation photos, as a straight line from the true shape to
the answer (`metrics.lean`). It is taken out at the very end, once: `log true = (log answer − shift) /
slope`. The two numbers are in `contract/model.json`. Taking it out earlier, inside both looks, was tried and
gained less.

## From an answer to a sentence

**Ranges.** The model's own spread says which photos are harder. How wide the range must be is measured:
it is made just wide enough that it held the truth for 80% of the validation photos.

**The verdict.** A photo is called wider only when the measured stretch is large *for how sure the model is
of this photo*. The limit is set so that 5 in 100 untouched validation photos would be called wider, and 5
narrower. That is strict on purpose. (The test photos were harder, and there it was about 10 wider. `evaluation.md`
tells why.) Many real stretches get no warning, so the page never says "not stretched". It says "no clear sign of
stretching", and it shows what an untouched photo like this one could measure.

**Doubt.** A picture that does not look like a room, or is longer than any single photo, gets no verdict and
no tools on the wall. The numbers are shown, with the reason not to trust them.

## The same answer in the browser

The model runs twice: in Python, where it is tested, and in the visitor's browser, where it is used. A test
result only means something if both give the same answer. The network itself is one file for both, run by the
same engine (ONNX Runtime). The step before it is not: Python squeezes with OpenCV, a browser cannot.

At first the browser's squeeze was off by one step of 255 in about 3 colour values of 1,000. That sounds like
nothing. But it could move the first guess a little, which could move the edge of a part by one pixel, and
the answer for that part could change by a tenth. So the browser's squeeze (`web/src/lib/squeeze.ts`) now
gives **the very same bytes** as OpenCV. This includes OpenCV's habit of rounding in single precision, with
halves to even. `contract/squeeze-cases.json` and a page check hold it to that.

## What this method cannot do

- Give a size in metres. One photo does not hold it.
- Find other edits: removed walls, added furniture, rooms that never existed.
- Read a photo stitched from several. There is no single lens to read.
- Tell a stretch from a cut that hides everything of a known form. An empty room says little, and the model
  then gives a wide range.

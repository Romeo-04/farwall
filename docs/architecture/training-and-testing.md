# How the model is made and tested

Turns folders of room photos into one small file that reads a lens and a shape, and measures how well it does on
photos by people it has never met. Why each step works is in [the methods](../methods.md); this note says
which code does it.

Status: matches the code at commit bc77d15

## Parts

**What are the parts, and which depends on which?**

```mermaid
flowchart LR
  sources["sources.py<br/>who is in which list"] --> data["data.py<br/>practice pictures"]
  data -->|"batches"| train["train.py<br/>learn"]
  teacher["teacher.py<br/>a larger network"] -->|"shapes"| train
  train -->|"answers"| exam["exam.py<br/>validation photos"]
  exam -->|"marks"| train
  train -->|"best.pt"| export["export.py<br/>to_onnx, fit"]
  export -->|"farwall.onnx"| evaluate["evaluate.py<br/>the final test"]
```

Notice: the final test hangs on the exported file, not on the training. It tests the very file that a visitor's
browser loads.

`exam.py` stands in the middle on purpose. The trainer, the export and the final test all ask their questions
through it, so "ranks 80 in 100 stretched photos rightly" means the same thing in each of them.

## Main path

**What happens during one training run?**

```mermaid
sequenceDiagram
  participant H as farwall.sources
  participant F as Feed
  participant L as train.learn
  participant T as Teacher
  participant R as Reader
  participant V as exam.Validation
  loop every batch of 64
    H->>F: pictures, values, known, natural
    F->>L: one batch
    L->>T: the pictures made for the second look
    T-->>L: a shape for each
    L->>R: all 64 pictures
    R-->>L: seven numbers for each
    L->>R: loss, then one small step
  end
  L->>V: grade(ask)
  V-->>L: lens_miss, stretch_rank, score
  L->>L: keep(best.pt), if no score was better
```

Notice: practice and exam are different things. Practice uses small pictures cut from small photos. The exam
is the whole method, two looks at real photos of a normal size, and it alone decides which version is kept.

**What happens in the final test?**

```mermaid
sequenceDiagram
  participant K as hand_check.py
  participant E as evaluate.py
  participant X as exam.py
  participant M as farwall.onnx
  participant O as rivals.py
  K->>K: keep(): results/test-photos.json
  E->>X: final_test(), then stretched() four times
  E->>M: ask: look_twice
  M-->>E: results/answers/farwall.json
  O->>X: the very same photos and files
  O->>O: results/answers/litecalib.json, geocalib.json
  E->>E: score(): results/test.json, page.json
```

Notice: the list of test photos was finished before any tool had answered. Every tool gets the same bytes, and all
of them are scored by the same function.

## Where it runs

**Which programs are running during training?**

```mermaid
flowchart TB
  subgraph helpers["4 helper programs, one thread each"]
    direction LR
    draw["sources.makers<br/>draw a photo"] --> make["data.save<br/>a practice picture"]
  end
  subgraph trainer["The training program"]
    direction LR
    feed["Feed<br/>one thread per helper"] --> learn["learn"] --> grade["Validation.grade<br/>every 1,500 steps"]
  end
  subgraph card["The graphics card"]
    direction LR
    teacher["Teacher"] ~~~ reader["Reader"]
  end
  helpers -->|"raw bytes through a pipe"| trainer
  trainer <-->|"64 pictures, their loss"| card
```

Notice: the helpers never load PyTorch. Each needs about 180 MB of memory instead of about 900, which is what makes
several of them possible on a laptop. A test holds `sources.py` to that.

The two free tools run in a program of their own (`scripts/rivals.py`), because each wants other versions
of the same libraries.

## When it fails

**What happens when the disk is nearly full?**

```mermaid
sequenceDiagram
  participant L as train.learn
  participant K as train.keep
  participant D as Disk
  L->>K: keep(weights, best.pt)
  K->>D: write best.new
  D-->>K: written
  K->>D: best.new becomes best.pt
  L->>D: disk_usage(run).free
  D-->>L: less than 0.4 GB
  L->>L: print "stopping", leave the loop
```

Notice: the old `best.pt` is only replaced by a finished file. If the disk fills up in the middle of writing, the
best version so far is still there.

| What goes wrong | Noticed by | What happens |
|---|---|---|
| A helper program stops | `Feed` gets nothing more from its pipe | training stops and points to the helper's own message; `best.pt` holds the best version so far |
| The answers belong to another model | `evaluate.py score` compares them with `model.json` | it stops and says which step to run again |
| A tool left out a hard photo | `score` looks up every photo by its number | it stops: nobody is scored on an easier list |
| Someone changes how pictures are made, and pixels give the shape away again | `test_the_pixels_of_a_photo_do_not_give_its_shape_away` | the test fails before any training starts |

## Types

**What does each step hand to the next?**

```mermaid
classDiagram
  class View {
    tan_x, tan_y
    lens_mm
    true_shape
  }
  class Reader {
    eyes, head
    forward(pictures) 7 numbers each
  }
  class Teacher {
    eyes, neck, head
    forward(pictures) shape, spread
  }
  class Looks {
    first: 2 rows
    second: 7 rows
    parts: 7 Part
  }
  class Answer {
    lens_mm, lens_spread
    true_shape, shape_spread
    room
  }
  class Reading {
    lens, true_shape, stretch: Ranged
    verdict
    is_room
  }
  View ..> Reader : data.answer
  Teacher ..> Reader : model.loss
  Reader ..> Looks : look_twice
  Looks ..> Answer : combine
  Answer ..> Reading : settle
```

Notice: `Answer` and `Reading` are the same two types as in the browser, with the same names. The scores use
`Reading`, which is what a visitor sees, and not the raw numbers of the network.

A batch is a plain tuple of four arrays: `pictures` (64 x 224 x 288 x 3), `values` and `known` (64 x 5: lens,
shape, up-down tilt, sideways lean, room) and `natural` (64: was this one made for the second look?). `known` is
what makes the mix of sources possible: a photo without a camera note has a 0 under "lens", and the lens is
simply not taught from it.

## Trace of one practice picture

A training photo from Wikimedia Commons: a room, 500 x 375 pixels, and the camera noted 15 mm. The network is the
one that the last training started from.

| # | Where | Receives | Does | Returns |
|---|---|---|---|---|
| 1 | `sources.py:102` `known` | a source of chance, and "for the second look" | draws a photo, rare lenses more often | the photo, 15.0 mm, chance of a room 0.998 |
| 2 | `data.py:142` `from_known_lens` | photo and lens | picks a longer lens from the same spot, turned a little aside. The first try, 16.5 mm and 3° aside, would look past the photo's edge. The second fits: **23.06 mm, shape 1.393**, 4.0° to the left, 6.9° down | the view, drawn as a file of 240 x 190 pixels, and its answer sheet |
| 3 | `data.py:51` `answer` | the view | writes lens and shape on a log scale | `[-0.0402, 0.3316, 0, 0, 1]`, known `[1, 1, 0, 0, 1]` |
| 4 | `data.py:93` `save` | the file | adds noise and compression by chance, squeezes it into the frame | 288 x 224 pixels |
| 5 | `sources.py:151` `read_batch` | bytes from the helper's pipe | puts 64 of them together | one batch |
| 6 | `train.py:39` `recolor` | the batch on the graphics card | changes light and colours | the same shapes |
| 7 | `teacher.py:43` `forward` | the pictures for the second look | reads the shape | 0.3590, which is **1.432** |
| 8 | `model.py:41` `forward` | all pictures | reads everything | lens 0.0563, which is **25.4 mm** (spread 0.099), shape 0.3240, which is **1.383** (spread 0.091), a room |
| 9 | `model.py:57` `loss` | both, and the answer sheet | adds up how unlikely the truth was: lens -1.338, shape -2.319, room 0.005, and 0.075 for the distance to the teacher | **-3.581** |
| 10 | `train.py:97` to `:103` | the loss of all 64 | one small step, then a step of the running average | a network that is a little better |

Look at step 2: the file is 240 x 190, so 1.263 wide for one high, but what it shows is 1.393. The file's pixels are
wrong on purpose, as if somebody had squeezed it. A network that trusts them learns nothing.

Look at step 9: the truth is 1.393, the teacher says 1.432, the small network 1.383. The small one is nearer to the
truth, and still its answer is drawn towards the teacher, by a little. That is not a mistake. Over
many pictures that look alike, the teacher's word is closer to what can be seen in them than one single truth
is. How sure the network says it is, the spread, is taught by the truth alone.

Underneath:

- The helper writes 12.4 MB for each batch into its pipe and then waits until the trainer has read them. The queue
  in `Feed` holds six batches, so neither side runs far ahead.
- `learn` works on numbers in 32 bits with the colours one after the other. On this graphics card
  that is three to four times faster than the usual tricks.
- What is graded and kept is not the network but a running average of its last thousand steps (`average`). It
  reads better than any single step.
- With `--slices 2` a batch goes through the card in two halves, and one step follows after both. It gives the
  same result with less memory on the card.

Cost: the run behind the model in use saw 24,000 batches of 64 pictures in 165 minutes, its 16 exams included. That is
about 170 pictures a second, on a laptop's RTX 3050 with 4 GB and with four helper programs. The export takes about four
minutes, because it reads all validation photos again with the finished file.

## Why this shape

- **Chosen:** helper programs that write bytes to a pipe. Making a picture takes longer than learning from it, and
  Python's threads wait for each other.
- **Rejected:** PyTorch's own loader. On Windows every one of its workers loads all of PyTorch, and that alone would
  fill the memory of this laptop.
- **Chosen:** the exam decides, and it is the whole method on whole photos. The loss on practice pictures cannot be
  trusted with that. In run 08 it kept falling while the typical lens miss on real photos rose from 7.4% to 8.9%.
- **Rejected:** two networks, one for each look. A network trained for the second look alone did no better there than
  the one that does both (`evaluation.md` has the log), and the page would have had to load twice as much.
- **Chosen:** a teacher that only exists during training. It reads shapes better, but its file would be ten times as
  large.
- This would change if training needed more than one graphics card. Then PyTorch's loader and its launcher
  would earn their place.

## Easy to get wrong

- The teacher that was used was trained in two goes with an earlier version of this code: 4,000 steps, then 12,000 more
  (`runs/lab2`, `runs/lab3`). `python -m farwall.teacher` does the same in one go of 16,000 steps. That one go has been
  tested on small pictures only, not run to its end.
- `farwall.onnx` and `model.json` belong together. The lean, the ranges and the limits were measured with that
  one file. Never copy one without the other; `sha256` tells whether they match.
- `best.pt` is the version with the best exam, `last.pt` the newest. Export takes `best.pt`.
- A person must never be in two lists. `gather` compares codes made from names, so the same person under two names
  would not be noticed.
- Run one training at a time, and tests one after the other beside it. Three test programs next to a training
  once used up all the memory of this computer, and everything stopped.
- `evaluate.py` without `--practice` is the final test. It runs once, after the model has been chosen.

# How good Farwall is

Farwall met three of the six targets for its model and missed the other three. Two misses are narrow: the lens, and
the range it gives with every answer, which fell short by a single photo. The third is not narrow. It sees a stretch
much better than chance, but not as well as was hoped.

Two free tools from research read the lens more exactly. Each is more than twenty times larger, and neither can tell a
stretched photo from an untouched one. Shown one of each, Farwall picks the right one four times out of five.

`ml/scripts/write_tables.py` writes every table on this page from the files in `ml/results/`. Nobody typed a
number into them. How the method works is in `methods.md`. Why the test has these rules is in
`decisions/what-counts-as-proof.md`.

## The targets

They were set before the test, in `goal-and-approach.md`.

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

The other targets are about the page. `npm run check:page` tries them in a real browser on the finished site,
with the server switched off while photos are being read.

| # | Check | Result |
|---|---|---|
| M6 | The browser gives the same answers as Python for the same pixels, within 1% | met |
| P1 | Checking a photo sends nothing over the network, and neither the page nor its reader is allowed to | met |
| P2 | A clear message for empty, broken, tiny and huge files, for files that are no picture, and for pictures that are no room | met |
| P3 | A photo can be checked by mouse, by finger and with the keyboard alone, and with reduced motion | met |
| P4 | The landing page can be read before the 3D has loaded, and without 3D | met |

## How the test was done

<!-- table: photos -->

| Test | Photos | People who took them |
| --- | --- | --- |
| Lens: rooms whose camera wrote down its lens | 139 | 100 |
| Stretch: these rooms and others, each in four versions | 318 | 245 |
| Pictures that show no room | 247 | 128 |

<!-- end -->

Nobody who took one of these photos took any of the practice photos. `data-card.md` tells where the photos come
from, and how it was decided which of them show a room.

- **Once.** Every choice was made on other photos, the validation photos. This test ran after the last choice.
- **The same files for everyone.** The two free tools read the very same files as Farwall, at the same size.
- **Stretched by a script.** Each photo of the stretch test comes in four versions: untouched, and made 10%, 20%
  and 30% wider. The untouched version was cut to the same shape and the same number of pixels as the
  widened ones. So the file itself gives nothing away, and a tool that only looks at the shape of the file is
  right half of the time.

How to read the numbers:

- **Typical miss**: half of the photos are read more exactly than this, half less. A miss of 10% at 26 mm is
  about 2.6 mm.
- **Averaged over four kinds of lens**: the typical miss for very wide, wide, normal and long lenses, then the
  average of the four. Half of the test photos come from a phone's main camera. Without this number, a tool that
  always says "26 mm" looks good.
- **Ranked first**: take one photo of each kind, for example one stretched and one untouched. How often does the
  tool put the right one first? 1.000 is always, 0.500 is a coin flip.
- **In brackets**: the test was scored 2,000 times, each time with other photographers drawn from the same list.
  95 of 100 scores fell between these two numbers. The width shows how much a result depends on who happened to
  be in the test.

## The lens

<!-- table: lens -->

|  | Typical miss | Averaged over four kinds of lens | Less than 25% off | Very wide ranked first | Very wide found | Wrongly called very wide | Model |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Farwall** | 10.6% (9.3% to 13.8%) | 11.2% (9.5% to 16.8%) | 82.0% | 0.968 (0.929 to 0.995) | 21 of 24 | 7 | 5.0 MB |
| GeoCalib | 7.5% (6.4% to 10.3%) | 7.8% (6.5% to 13.0%) | 83.5% | 0.988 (0.972 to 0.998) | 21 of 24 | 4 | 116.1 MB |
| LiteCalib small | 6.8% (5.6% to 8.3%) | 7.2% (5.5% to 10.1%) | 92.1% | 0.993 (0.980 to 1.000) | 22 of 24 | 2 | 107.4 MB |
| Always saying 26 mm | 8.3% (5.0% to 8.3%) | 34.1% (30.0% to 42.3%) | 69.8% | 0.500 (0.500 to 0.500) | 0 of 24 | 0 | none |

<!-- end -->

The same by kind of lens:

<!-- table: kinds -->

| Typical miss | Very wide (24 photos) | Wide (26 photos) | Normal (68 photos) | Long (21 photos) |
| --- | --- | --- | --- | --- |
| **Farwall** | 9.7% | 8.7% | 11.2% | 15.1% |
| GeoCalib | 5.6% | 8.7% | 7.6% | 9.5% |
| LiteCalib small | 7.4% | 9.8% | 5.7% | 5.9% |
| Always saying 26 mm | 85.7% | 8.3% | 3.9% | 38.5% |

<!-- end -->

Farwall finds very wide photos about as often as the two free tools, but it also calls more of the others very wide.
With long lenses it is clearly less exact than they are.

**The last row looks better than it is.** Always saying "26 mm" has a smaller typical miss than Farwall, because half of
the photos were taken with about that lens. It finds none of the very wide photos, and those are what Farwall is for.
The average over four kinds of lens shows this. It was added before the test, for this reason.

**Validation had promised more.** On the validation photos this network missed the lens by far less, as the log of tries
below shows. The reason was found after the test: one photographer had taken more than a third of the validation
photos (`ml/results/photos.json`), most of them very wide and easy to read. When each photographer counts for three photos at
most, as in the test, validation says nearly the same as the test. Two smaller reasons add to it. A scene classifier had
picked the validation photos and kept only the rooms it was sure of, while the test photos were sorted by eye. And the
best of many exams was kept, which is always partly luck.

## The stretch

<!-- table: stretch -->

|  | 10% wider | 20% wider | 30% wider | What it read from a photo made 20% wider |
| --- | --- | --- | --- | --- |
| **Farwall** | 0.668 (0.654 to 0.686) | 0.802 (0.782 to 0.825) | 0.884 (0.865 to 0.904) | 1.20 |
| GeoCalib | cannot tell | cannot tell | cannot tell | nothing |
| LiteCalib small | 0.514 (0.496 to 0.532) | 0.509 (0.486 to 0.533) | 0.510 (0.482 to 0.538) | 1.00 |

<!-- end -->

Shown an untouched photo and one that was made a fifth wider, Farwall picks the right one four times out of five. That
is far from a guess, and clearly below the target.

LiteCalib has a setting for pixels that are not square, which is what a stretch makes of them. It was switched on here,
and still did no better than a coin. GeoCalib takes square pixels for granted, so it has no answer.

## What the page says about a stretch

The page calls a photo wider only when the reading is far off *for how sure the model is about this photo*. The
limit was set on validation photos, so that 5 of 100 untouched photos would be called wider by mistake.

<!-- table: verdict -->

| The photo was made wider by | Called wider | Called narrower |
| --- | --- | --- |
| nothing | 9.8% (6.5% to 13.1%) | 2.5% |
| 10% | 21.4% (17.0% to 26.0%) | 0.3% |
| 20% | 42.8% (37.5% to 48.5%) | 0.3% |
| 30% | 61.3% (55.8% to 66.9%) | 0.3% |

<!-- end -->

Untouched photos were called wider about twice as often as planned. The limit was set on the validation photos, and
those were easier than the test, as told above. Fewer than half of the photos that were made a fifth wider get a warning.
So a photo without a warning may still be stretched, and the page says so. It hardly ever calls a widened photo narrower.

## What each step brings

The same network, used in three ways on the same test files. `methods.md` explains why Farwall looks twice.

<!-- table: ways -->

|  | Typical miss of the lens | Photos widened by 20% ranked above untouched ones |
| --- | --- | --- |
| One look at the whole photo | 12.0% | 0.779 |
| and its mirror image | 11.1% | 0.781 |
| and seven parts of it, as Farwall does | 10.6% | 0.802 |

<!-- end -->

## Pictures that show no room

<!-- table: doubt -->

|  | Called "no room" |
| --- | --- |
| 247 pictures of other things | 89.1% |
| 139 rooms | 17.3% |

<!-- end -->

The first list was sorted by a scene classifier, not by eye. A few of its pictures may show a room after all.

## Where it fails

After the test, the worst answers were looked at one by one. Nothing was changed because of them.

- **The lens** goes wrong most often in dark rooms, in close-ups, and in photos aimed steeply up or down. Upright photos
  are read less exactly than lying ones.
- **A stretch that is not there** is seen mostly in close-ups, in dark or upright photos, in nearly empty rooms, and where
  the furniture is unusually low.
- **"No room"** is said too often. The rooms that Farwall refused look unlike a home: a log cabin, a stone vault, a
  bar, an office, a lecture room. Others are very dark. It had read their lens about as well as that of the other rooms, so
  the doubt was not needed.
- **One camera note is wrong.** It says 62 mm, where all three tools read a very wide lens. The photo stayed in the test.
  Taking it out after seeing the answers would have been cheating.

## What was tried

Every network below read the same validation photos, not the test photos. `ml/scripts/grade_runs.py` graded them
all with the same exam. The last column shows only the second look, cut as if the file was untouched, because two
of the networks were made for nothing else. The column with three photos of each photographer was added after the final
test. It would have led to the same choice.

<!-- table: tries -->

| What was tried | Numbers in the network | Typical miss of the lens | At most three photos of each photographer | Averaged over four kinds of lens | Widened by 20%, both looks | Widened by 20%, second look alone |
| --- | --- | --- | --- | --- | --- | --- |
| The small network after 3,200 steps | 2.5 M | 10.4% | 14.0% | 12.1% | 0.751 | 0.743 |
| The same after 17,200 steps | 2.5 M | 8.2% | 10.6% | 9.6% | 0.803 | 0.793 |
| A larger network, 6,000 steps, with practice pictures whose pixels give nothing away | 8.5 M | 8.9% | 12.8% | 11.9% | 0.754 | 0.744 |
| The small network again, 4,000 more steps with those practice pictures | 2.5 M | 8.0% | 11.1% | 9.9% | 0.781 | 0.772 |
| The small network, 10,000 more steps on the second look only | 2.5 M | not asked | not asked | not asked | not asked | 0.795 |
| The teacher, 16,000 steps on the second look only | 25.0 M | not asked | not asked | not asked | not asked | 0.837 |
| **The small network after 19,500 more steps, taught by the teacher (in use)** | 2.5 M | 6.0% | 10.0% | 7.8% | 0.798 | 0.787 |

<!-- end -->

What these tries taught:

- **The first good score was wrong.** On the first exam, the network in the second line scored 0.855 for photos
  widened by 20%. It was reading traces of the pixel grid. `methods.md` tells how this was found and closed.
- **A larger network did not help.** It needs four to five times the work in a browser and was behind when it was
  stopped. It might have caught up with much more practice. That was not tried.
- **Two networks did not help.** One that does only the second look was no better at it than the one that does both.
- **More looks did not help.** Thirteen parts instead of seven scored the same. A third look after the second scored
  lower.
- **A much larger network does see more**, and the small one could not take that over. The teacher finds stretches
  better than every small network. But the small network that it taught finds them no better than the one it started
  from. Its lens got better. That may also come from the longer practice: what the teacher added was not tested alone.

## What might come next

The most useful first.

1. **Validation photos like the test photos**: sorted by eye, at most three of each photographer. Then the limits for
   warnings and ranges would keep what they promise.
2. **More photographers.** Rooms with a noted lens come from only a few hundred people.
3. **Practice on what goes wrong**: dark rooms, upright photos, close-ups, and rooms that are no home.
4. **New test photos** before the next model. These ones have been seen, so they cannot judge a second time.
5. **Real listings.** For that, somebody has to photograph rooms with known lenses, the way they are photographed to be
   let.

## How to repeat it

The photos have to be fetched first: `data-card.md` has the commands. Then, in `ml/`:

```sh
python scripts/grade_runs.py data            # the log of tries, on validation photos
python scripts/evaluate.py data ask          # Farwall reads every test file
python scripts/rivals.py data litecalib ...  # each free tool reads the same files, in a Python of its own
python scripts/rivals.py data geocalib ...
python scripts/evaluate.py data score        # all scores
python scripts/write_tables.py               # the tables on this page
```

`python scripts/rivals.py --help` lists what a free tool needs. The test photos can only be used once for a given
model: whoever changes the model after looking at these numbers needs new test photos.

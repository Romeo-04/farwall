# Model card

What Farwall's model is, what it may be used for, and where to be careful with it.

| | |
|---|---|
| What it does | Reads from a photo of a room how wide the lens was, and what shape the photo had when it was taken |
| File | `contract/farwall.onnx`, an ONNX file (opset 17) with its numbers stored in 16 bits. `contract/model.json` holds its size, its checksum and the limits that belong to it |
| Network | MobileNetV4 small, with a head of two layers |
| Made | December 2026. Trained and tested on one laptop |
| Licence | The code: MIT. The file: see "An open question" below |

## Meant for

- People who look at photos of hotel rooms or flats and want to know how much deeper the room looks than it would in a
  normal phone photo.
- People who photograph a room and want to show it as it is.
- Anyone who studies how far a very small network gets with this.

## Not meant for

- **Saying that somebody cheated.** A wide lens is often the only way to get a small room into one picture. And the
  model errs: the tables below say how often.
- **Measuring a room.** One photo does not hold its size.
- **Proof in a dispute.**
- **Other pictures**: outdoor photos, faces, documents, drawings, pictures made by a computer.
- **Other edits**, such as removed walls or added furniture. It cannot see them.

## What goes in and what comes out

In, as `pictures`: any number of pictures of 288 x 224 pixels, one after the other, with red, green and blue side by
side and values from 0 to 1. The whole photo is squeezed into that size, whatever its shape was.

Out, as `rows`: seven numbers for each picture.

| | Name | What it says |
|---|---|---|
| 0 | `lens` | The logarithm of the lens in mm, minus the logarithm of 24 |
| 1 | `shape` | The logarithm of the true shape: width divided by height when the photo was taken |
| 2 | `pitch` | How far the camera looked up, in units of 30 degrees |
| 3 | `roll` | How far it leaned, in units of 10 degrees |
| 4 | `room` | Whether this is the inside of a room: above 0 is more likely than not |
| 5, 6 | `lens_spread`, `shape_spread` | How far off the first two may be, on the same logarithmic scale |

One such row is one look. Farwall looks nine times at each photo, averages, and takes out a known lean
(`methods.md`). The tables below hold for that whole method, not for a single row. Use it like this, in `ml/`:

```python
import json

import cv2

from farwall import reading, served

about = json.loads((served.CONTRACT / "model.json").read_text(encoding="utf8"))
ask = served.open_model(served.CONTRACT / about["file"])

photo = cv2.imread("room.jpg")
[answer] = reading.read(ask, [photo])
found = reading.settle(answer, photo.shape[1] / photo.shape[0], about)

print(f"lens {found.lens.value:.0f} mm, between {found.lens.low:.0f} and {found.lens.high:.0f}")
print(f"stretch {found.stretch.value:.2f}, verdict: {found.verdict}, a room: {found.is_room}")
```

In a browser, `web/src/lib/reader.ts` does the same.

## What it learned from

Rooms in 360° photos, rooms whose camera wrote down its lens, other rooms, and pictures of other things. All were
published under open licences or without rights reserved. `data-card.md` counts them and names the sources.

## How good it is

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

The typical miss of the lens by kind of lens:

<!-- table: kinds -->

| Typical miss | Very wide (24 photos) | Wide (26 photos) | Normal (68 photos) | Long (21 photos) |
| --- | --- | --- | --- | --- |
| **Farwall** | 9.7% | 8.7% | 11.2% | 15.1% |
| GeoCalib | 5.6% | 8.7% | 7.6% | 9.5% |
| LiteCalib small | 7.4% | 9.8% | 5.7% | 5.9% |
| Always saying 26 mm | 85.7% | 8.3% | 3.9% | 38.5% |

<!-- end -->

`evaluation.md` has the rest: the free tools beside it, the rules of the test, and where it fails.

## Where to be careful

- **Larger tools read the lens better.** Where neither the size nor privacy matters, use GeoCalib or LiteCalib for the
  lens. They do not see a stretch.
- **It was not tested on listings.** The test photos were taken by volunteers and Flickr users. Photos made to sell or
  rent a room are chosen, lit and edited in other ways.
- **"No clear sign of stretching" is not "not stretched".** Many real stretches get no warning. `evaluation.md` says
  how many.
- **An untouched photo can get a warning too.** The limit was meant to let 5 of 100 through by mistake. In the test it
  was about twice as many.
- **Dark rooms, close-ups, upright photos, and photos aimed steeply up or down** are read less well.
- **Rooms that look unlike a home**, such as a bar or an office, are often called "no room".
- **Unusual furniture.** The model knows a stretch by the form of furniture. Low tables, furniture for children or a very
  low ceiling could look like a stretch to it. Nobody has tested this.
- **Whose rooms?** Nobody has checked which countries and which kinds of home are missing from the photos. It may read
  the rooms it has seen little of less well.
- **The range says something about many photos**, not about one: 80 of 100 ranges should hold the truth. In the test it
  was a little less often.

## An open question

The model learned from photos under licences such as CC BY and CC BY-SA. Whether a network is a changed copy of the photos
it learned from is not settled, and the answer may differ from country to country. The file holds no photos. Until this is
clear, treat it as something to try and to study, and ask a lawyer before building a business on it.

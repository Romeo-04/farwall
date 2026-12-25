"""Reads photos the way the browser does: one look at the whole, then a second look at its parts.

The first look says roughly how far the squeezed photo is from its true shape. The second look uses
that to cut parts which should look natural, and the model says what is still off. Each part holds
other furniture, so their answers are averaged. The shape of the file is used in neither look.

`contract/look-cases.json` holds worked examples. `web/src/lib/look.ts` must give the same numbers.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import data, geometry as g, metrics

NATURAL = g.FRAME[0] / g.FRAME[1]
# Size, then place across and up-down: 0 is the left or upper edge, 1 the right or lower one.
PLACES = ((1.0, 0.5, 0.5), (0.62, 0.0, 0.7), (0.62, 1.0, 0.7), (0.62, 0.5, 0.6),
          (0.62, 0.5, 1.0), (0.62, 0.25, 0.3), (0.62, 0.75, 0.3))
# A photo with a longer side than this is made smaller once, before any look. The rest would only cost time.
LARGEST = 1024


@dataclass(frozen=True)
class Part:
    """A box inside a photo, as shares of its width and height."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class Answer:
    """What the model makes of one photo. The spreads are on a log scale."""

    lens_mm: float
    lens_spread: float
    true_shape: float
    shape_spread: float
    room: float


@dataclass(frozen=True)
class Ranged:
    value: float
    low: float
    high: float


@dataclass(frozen=True)
class Reading:
    """What the page shows for one photo."""

    lens: Ranged
    true_shape: Ranged
    stretch: Ranged
    verdict: str  # "wider", "narrower" or "natural"
    is_room: bool


def natural_parts(true_shape: float) -> list[Part]:
    """Parts with the frame's own shape, provided that the photo's true shape is `true_shape`."""
    width, height = min(1.0, NATURAL / true_shape), min(1.0, true_shape / NATURAL)
    return [Part((1 - width * size) * x, (1 - height * size) * y, width * size, height * size)
            for size, x, y in PLACES]


def whole(value: float) -> int:
    """The nearest whole number. Python's own round() goes to even numbers, and the browser's does not."""
    return math.floor(value + 0.5)


def copy_size(width: int, height: int) -> tuple[int, int]:
    """The size of the copy that both looks use."""
    share = min(1.0, LARGEST / max(width, height))
    return max(1, whole(width * share)), max(1, whole(height * share))


def copy_of(photo: np.ndarray) -> np.ndarray:
    return g.squeeze(photo, copy_size(photo.shape[1], photo.shape[0]))


def pixels(part: Part, width: int, height: int) -> tuple[int, int, int, int]:
    """The part of a photo of this size as x, y, width and height in whole pixels."""
    w, h = max(1, whole(width * part.width)), max(1, whole(height * part.height))
    return min(whole(width * part.x), width - w), min(whole(height * part.y), height - h), w, h


def cut(photo: np.ndarray, part: Part) -> np.ndarray:
    """The part, squeezed into the model's frame."""
    x, y, w, h = pixels(part, photo.shape[1], photo.shape[0])
    return g.squeeze(photo[y:y + h, x:x + w])


def average(values, spreads) -> tuple[float, float]:
    """Surer answers count for more. The spread stays that of a typical answer."""
    values, weights = np.asarray(values, float), 1 / np.asarray(spreads, float)
    return float((values * weights).sum() / weights.sum()), float(len(weights) / weights.sum())


def whole_from_part(lens_mm: float, shape: float, part: Part) -> tuple[float, float]:
    """The lens and true shape of a photo, from those of a part cut from its middle."""
    seen = g.View.from_lens(lens_mm, shape)
    whole = g.View(seen.tan_x / part.width, seen.tan_y / part.height)
    return whole.lens_mm, whole.true_shape


def combine(first, second, parts) -> Answer:
    """`first` holds the model's rows for the whole photo and its mirror image, `second` one row per part."""
    first, second = np.asarray(first, float), np.asarray(second, float)
    shapes = list(first[:, 1]) + [row[1] + math.log(p.height / p.width) for row, p in zip(second, parts)]
    lenses = list(first[:, 0] + data.LENS_CENTRE)
    middle = [i for i, (_, x, y) in enumerate(PLACES) if (x, y) == (0.5, 0.5)]
    for i in middle:
        row = second[i]
        lenses.append(math.log(whole_from_part(math.exp(row[0] + data.LENS_CENTRE), math.exp(row[1]), parts[i])[0]))
    lens, lens_spread = average(lenses, list(first[:, 5]) + [second[i][5] for i in middle])
    shape, shape_spread = average(shapes, list(first[:, 6]) + list(second[:, 6]))
    return Answer(math.exp(lens), lens_spread, math.exp(shape), shape_spread,
                  float(1 / (1 + math.exp(-first[:, 4].mean()))))


def settle(answer: Answer, file_shape: float, about: dict) -> Reading:
    """The answer beside the file it came from. `about` is `contract/model.json`.

    The browser twin is `readingOf` in `web/src/lib/reading.ts`. Only here does the shape of the file count.
    """
    def ranged(value, spread):
        return Ranged(value, value * math.exp(-spread), value * math.exp(spread))
    shape = ranged(math.exp(metrics.straighten(math.log(answer.true_shape), about["lean"])),
                   answer.shape_spread * about["range"]["shape"])
    stretch = Ranged(file_shape / shape.value, file_shape / shape.high, file_shape / shape.low)
    sure = math.log(stretch.value) / answer.shape_spread
    return Reading(ranged(answer.lens_mm, answer.lens_spread * about["range"]["lens"]), shape, stretch,
                   "wider" if sure > about["verdict"]["wider"] else "narrower" if sure < about["verdict"]["narrower"] else "natural",
                   answer.room >= about["room_at_least"])


@dataclass(frozen=True)
class Looks:
    """All the model said about one photo: `combine` turns it into an answer."""

    first: np.ndarray
    second: np.ndarray
    parts: list[Part]


def look_twice(ask, photos) -> list[Looks]:
    """`ask` takes a stack of squeezed pictures and returns one row of `model.OUTPUTS` for each."""
    photos = [copy_of(photo) for photo in photos]
    whole_ones = [g.squeeze(photo) for photo in photos]
    first = ask(np.stack([view for picture in whole_ones for view in (picture, picture[:, ::-1])])).reshape(len(photos), 2, -1)
    parts = [natural_parts(math.exp(average(rows[:, 1], rows[:, 6])[0])) for rows in first]
    second = ask(np.stack([cut(photo, part) for photo, mine in zip(photos, parts) for part in mine]))
    return [Looks(*looks) for looks in zip(first, second.reshape(len(photos), len(PLACES), -1), parts)]


def read(ask, photos) -> list[Answer]:
    return [combine(looks.first, looks.second, looks.parts) for looks in look_twice(ask, photos)]

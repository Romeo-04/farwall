"""Training pictures with exact answers.

Three sources, each good at something different:

- 360 degree photos: any lens, any direction, exact answers for both lens and shape.
- Room photos whose camera noted the lens: real cameras and real processing.
- Room photos with no lens note: they still show what an unstretched room looks like.

Every sample ends up squeezed to one frame, so the model never sees the shape of a file.

A photo's own pixels are square, and small photos carry traces of them into the frame: blocks of
compression, edges that are a little softer one way. Those traces tell the true shape without a look at
the room, and they are gone in any photo of a normal size. So every sample is first saved at a random
size and proportion (`file_size`), as if somebody had stretched it, and only then squeezed.
"""

from __future__ import annotations

import collections
import hashlib
import json
import math
import pathlib

import cv2
import numpy as np

from . import geometry as g

# The columns of the answer sheet. A weight of 0 means "unknown for this picture".
TARGETS = ("lens", "shape", "pitch", "roll", "room")
LENS_CENTRE = math.log(24.0)
LENS_RANGE = (11.0, 50.0)
SHAPE_RANGE = (0.5, 2.1)
NEARLY = 0.17  # How far the shapes for the second look stray from the frame's own, on a log scale.
SOFTEST = 0.42  # A sample is never saved with fewer pixels than this share of the frame.


def split_of(photographer: str, test=24, val=10) -> str:
    """Every photo by one person lands in one split. The shares are in people out of a hundred."""
    bucket = int(hashlib.sha1(photographer.encode()).hexdigest()[:8], 16) % 100
    return "test" if bucket < test else "val" if bucket < test + val else "train"


def read_rows(path: pathlib.Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.open(encoding="utf8")]


def answer(view: g.View | None = None, shape: float | None = None, pitch=None, roll=None, room: float | None = 1.0):
    """The answer sheet of one picture. Leave out what is not known, and it will not be trained on."""
    values = np.zeros(len(TARGETS), np.float32)
    known = np.zeros(len(TARGETS), np.float32)
    if view is not None:
        values[0], known[0] = math.log(view.lens_mm) - LENS_CENTRE, 1
        shape = view.true_shape
    if shape is not None:
        values[1], known[1] = math.log(shape), 1
    if pitch is not None:
        values[2], known[2] = pitch / 30, 1
        values[3], known[3] = roll / 10, 1
    if room is not None:
        values[4], known[4] = room, 1
    return values, known


def pick_shape(rng, natural: bool) -> float:
    """Any shape for the first look. For the second one that looks natural in the frame, or nearly.

    No shape is more common than its neighbours, so the model cannot lean on "4:3 is likely".
    """
    if natural:
        return float(np.clip(g.FRAME[0] / g.FRAME[1] * math.exp(rng.normal(0, NEARLY)), *SHAPE_RANGE))
    return float(np.exp(rng.uniform(math.log(SHAPE_RANGE[0]), math.log(SHAPE_RANGE[1]))))


# --- how a sample is saved ------------------------------------------------------------------------

def most_pixels(across: float, updown: float) -> float:
    """The largest share of the frame's size at which this many pixels still blend into their neighbours."""
    return min(across / g.FRAME[0], updown / g.FRAME[1]) / 1.25


def file_size(rng, most: float) -> tuple[int, int]:
    """A width and height in pixels that say nothing about what the sample shows."""
    share = max(SOFTEST, min(most, 1.6) / (1 if rng.random() < 0.5 else rng.uniform(1, 2.2)))
    lean = rng.uniform(-0.35, 0.35)
    return (max(24, round(g.FRAME[0] * share * math.exp(min(0, lean)))),
            max(24, round(g.FRAME[1] * share * math.exp(min(0, -lean)))))


def save(rng, picture):
    """Noise and compression at the size of the file, then into the frame. `train.recolor` does the rest."""
    if rng.random() < 0.3:
        cv2.setRNGSeed(int(rng.integers(2 ** 31)))
        noise = cv2.randn(np.empty(picture.shape, np.int16), (0, 0, 0), (rng.uniform(1, 9),) * 3)
        picture = cv2.add(picture, noise, dtype=cv2.CV_8U)
    if rng.random() < 0.4:
        _, packed = cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(35, 95))])
        picture = cv2.imdecode(packed, cv2.IMREAD_COLOR)
    return g.squeeze(picture)


def shrink(rng, cut):
    height, width = cut.shape[:2]
    return cv2.resize(cut, file_size(rng, most_pixels(width, height)), interpolation=cv2.INTER_AREA)


# --- one sample from each source, at the size of its file ------------------------------------------

def levels(panorama) -> list[np.ndarray]:
    """The panorama, half of it, a quarter of it: `look` must not skip pixels, or thin lines break up."""
    out = [panorama]
    for _ in range(3):
        out.append(cv2.resize(out[-1], None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA))
    return out


def from_panorama(rng, panorama: list[np.ndarray], natural: bool, room=1.0):
    """`panorama` comes from `levels`."""
    per_radian = panorama[0].shape[1] / (2 * math.pi)
    seen = lambda view: (2 * view.tan_x * per_radian, 2 * view.tan_y * per_radian)  # noqa: E731  In pixels.
    # A small panorama cannot show what a long lens sees: it would be a blur.
    longest = min(LENS_RANGE[1], per_radian * g.FILM_DIAGONAL_MM / (1.25 * 0.5 * math.hypot(*g.FRAME)))

    def draw_view():
        return g.View.from_lens(float(np.exp(rng.uniform(math.log(LENS_RANGE[0]), math.log(longest)))),
                                pick_shape(rng, natural))

    view, another = draw_view(), draw_view()
    # As soft as another view would have been, or soft pictures would always mean long lenses.
    width, height = file_size(rng, min(most_pixels(*seen(view)), most_pixels(*seen(another))))
    skipped = min(seen(view)[0] / width, seen(view)[1] / height)
    level = min(max(0, int(math.log2(max(1.0, skipped)))), len(panorama) - 1)
    pitch = float(np.clip(rng.normal(-3, 9), -35, 35))
    roll = float(np.clip(rng.normal(0, 1.8), -8, 8))
    picture = g.look(panorama[level], view, yaw=rng.uniform(0, 360), pitch=pitch, roll=roll, size=(width, height))
    return picture, answer(view, pitch=pitch, roll=roll, room=room)


def from_known_lens(rng, photo, lens_mm, natural: bool, room=1.0):
    height, width = photo.shape[:2]
    taken = g.View.from_lens(lens_mm, width / height)
    choice = rng.random()
    if choice < 0.45:
        # Another lens from the same spot, looking a little to one side.
        for _ in range(6):
            wanted = g.View.from_lens(lens_mm * math.exp(rng.uniform(0.03, 0.75)), pick_shape(rng, natural))
            room_x = math.degrees(math.atan(taken.tan_x)) - wanted.across_deg / 2
            room_y = math.degrees(math.atan(taken.tan_y)) - wanted.updown_deg / 2
            if room_x <= 0 or room_y <= 0:
                continue
            size = file_size(rng, most_pixels(width * wanted.tan_x / taken.tan_x, height * wanted.tan_y / taken.tan_y))
            picture = g.reframe(photo, taken, wanted, yaw=rng.uniform(-room_x, room_x),
                                pitch=rng.uniform(-room_y, room_y), roll=rng.normal(0, 1.5), size=size)
            if picture is not None:
                return picture, answer(wanted, room=room)
    if choice < 0.9:
        picture, box = crop(rng, photo, natural, smallest=0.55, off_centre=0.12)
        wanted = g.View(taken.tan_x * box[2] / width, taken.tan_y * box[3] / height)
        return shrink(rng, picture), answer(wanted, room=room)
    return shrink(rng, photo), answer(taken, room=room)


def from_plain_photo(rng, photo, natural: bool, room=1.0):
    """Nobody noted the lens, so this teaches the shape alone."""
    if rng.random() < 0.1:
        picture = photo
    else:  # Small parts too: the second look zooms in on them.
        picture, _ = crop(rng, photo, natural, smallest=0.25, off_centre=1.0)
    return shrink(rng, picture), answer(shape=picture.shape[1] / picture.shape[0], room=room)


def crop(rng, photo, natural, smallest, off_centre):
    """Cut out a box of random shape and size. Returns the cut and its (x, y, width, height)."""
    height, width = photo.shape[:2]
    shape = pick_shape(rng, natural)
    full_w, full_h = min(width, height * shape), min(height, width / shape)
    # A small part of a small photo holds too few pixels to show anything.
    enough = min(1.0, max(0.75 * g.FRAME[0] / full_w, 0.75 * g.FRAME[1] / full_h))
    scale = max(enough, rng.uniform(smallest, 1) ** 0.5)
    w, h = min(int(full_w * scale), width), min(int(full_h * scale), height)
    free_x, free_y = (width - w) / 2, (height - h) / 2
    reach_x, reach_y = min(free_x, off_centre * width), min(free_y, off_centre * height)
    x = int(round(free_x + rng.uniform(-reach_x, reach_x)))
    y = int(round(free_y + rng.uniform(-reach_y, reach_y)))
    return photo[y:y + h, x:x + w], (x, y, w, h)


def flip(rng, picture, values):
    if rng.random() < 0.5:
        picture = picture[:, ::-1]
        values = values.copy()
        values[3] = -values[3]
    return picture, values


# --- mixing the sources ---------------------------------------------------------------------------

def is_room(chance: float) -> float | None:
    """The scene classifier's word, used only when it is sure."""
    return 1.0 if chance >= 0.6 else 0.0 if chance <= 0.06 else None


def load(path) -> np.ndarray:
    # imread cannot open non-ASCII paths on Windows. File names here are ids, folders may not be.
    return cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)


class PanoramaPool:
    """Keeps a few decoded panoramas in memory and swaps them slowly, because decoding is dear."""

    def __init__(self, paths, size, seed):
        self.paths = list(paths)
        order = np.random.default_rng(seed).permutation(len(self.paths))[:size]
        self.slots = [self._open(i) for i in order]
        self.uses = 0

    def _open(self, i):
        return levels(load(self.paths[i])), self.paths[i]

    def draw(self, rng):
        self.uses += 1
        if self.uses % 12 == 0:
            self.slots[int(rng.integers(len(self.slots)))] = self._open(int(rng.integers(len(self.paths))))
        return self.slots[int(rng.integers(len(self.slots)))]


def batches(makers, shares, batch, seed=0, natural=0.5):
    """An endless stream of mixed pictures, each with its answers and a mark if it was made for the second look.

    `natural` is the share of those.
    """
    rng = np.random.default_rng(seed)
    names = [n for n in shares if n in makers and shares[n] > 0]
    weights = np.array([shares[n] for n in names], float)
    while True:
        pictures, values, known, second = [], [], [], rng.random(batch) < natural
        for name, look in zip(rng.choice(names, batch, p=weights / weights.sum()), second):
            picture, (v, k) = makers[name](rng, look)
            picture, v = flip(rng, save(rng, picture), v)
            pictures.append(picture)
            values.append(v)
            known.append(k)
        yield np.stack(pictures), np.stack(values), np.stack(known), second


def balanced_by_lens(rows, power=0.5):
    """Draw rare lenses more often, and prolific photographers less."""
    bins = [round(math.log(r["f35"]) * 6) for r in rows]
    lens = collections.Counter(bins)
    person = collections.Counter(r["grp"] for r in rows)
    weights = np.array([lens[b] ** -power * person[r["grp"]] ** -power for b, r in zip(bins, rows)])
    return np.cumsum(weights / weights.sum())


def draw(rng, cumulative) -> int:
    return min(int(np.searchsorted(cumulative, rng.random())), len(cumulative) - 1)

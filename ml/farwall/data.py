"""Training pictures with exact answers.

Three sources, each good at something different:

- 360 degree photos: any lens, any direction, exact answers for both lens and shape.
- Room photos whose camera noted the lens: real cameras and real processing.
- Room photos with no lens note: they still show what an unstretched room looks like.

Every sample ends up squeezed to one frame, so the model never sees the shape of a file.
"""

from __future__ import annotations

import collections
import hashlib
import json
import math
import pathlib
import queue
import threading

import cv2
import numpy as np

from . import geometry as g

# The columns of the answer sheet. A weight of 0 means "unknown for this picture".
TARGETS = ("lens", "shape", "pitch", "roll", "room")
LENS_CENTRE = math.log(24.0)
LENS_RANGE = (11.0, 50.0)
SHAPE_RANGE = (0.5, 2.1)


def split_of(photographer: str) -> str:
    """Every photo by one person lands in one split."""
    bucket = int(hashlib.sha1(photographer.encode()).hexdigest()[:8], 16) % 100
    return "test" if bucket < 24 else "val" if bucket < 34 else "train"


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


def pick_shape(rng) -> float:
    """Half common camera shapes, half anything, so the model cannot lean on '4:3 is likely'."""
    if rng.random() < 0.4:
        shape = rng.choice([4 / 3, 4 / 3, 1.5, 1.5, 16 / 9, 1.0])
        return float(shape if rng.random() < 0.72 else 1 / shape)
    return float(np.exp(rng.uniform(math.log(SHAPE_RANGE[0]), math.log(SHAPE_RANGE[1]))))


# --- one sample from each source ------------------------------------------------------------------

def from_panorama(rng, panorama, room=1.0):
    view = g.View.from_lens(float(np.exp(rng.uniform(*np.log(LENS_RANGE)))), pick_shape(rng))
    pitch = float(np.clip(rng.normal(-3, 9), -35, 35))
    roll = float(np.clip(rng.normal(0, 1.8), -8, 8))
    picture = g.look(panorama, view, yaw=rng.uniform(0, 360), pitch=pitch, roll=roll)
    return picture, answer(view, pitch=pitch, roll=roll, room=room)


def from_known_lens(rng, photo, lens_mm, room=1.0):
    height, width = photo.shape[:2]
    taken = g.View.from_lens(lens_mm, width / height)
    choice = rng.random()
    if choice < 0.45:
        # Another lens from the same spot, looking a little to one side.
        for _ in range(6):
            wanted = g.View.from_lens(lens_mm * math.exp(rng.uniform(0.03, 0.75)), pick_shape(rng))
            room_x = math.degrees(math.atan(taken.tan_x)) - wanted.across_deg / 2
            room_y = math.degrees(math.atan(taken.tan_y)) - wanted.updown_deg / 2
            if room_x <= 0 or room_y <= 0:
                continue
            picture = g.reframe(photo, taken, wanted, yaw=rng.uniform(-room_x, room_x),
                                pitch=rng.uniform(-room_y, room_y), roll=rng.normal(0, 1.5))
            if picture is not None:
                return picture, answer(wanted, room=room)
    if choice < 0.8:
        picture, box = crop(rng, photo, smallest=0.55, off_centre=0.12)
        wanted = g.View(taken.tan_x * box[2] / width, taken.tan_y * box[3] / height)
        return g.squeeze(picture), answer(wanted, room=room)
    return g.squeeze(photo), answer(taken, room=room)


def from_plain_photo(rng, photo, lens_mm=None, room=1.0):
    height, width = photo.shape[:2]
    if rng.random() < 0.3:
        picture, box = photo, (0, 0, width, height)
    else:
        picture, box = crop(rng, photo, smallest=0.5, off_centre=0.15 if lens_mm else 1.0)
    view = None
    if lens_mm:
        taken = g.View.from_lens(lens_mm, width / height)
        view = g.View(taken.tan_x * box[2] / width, taken.tan_y * box[3] / height)
    return g.squeeze(picture), answer(view, shape=box[2] / box[3], room=room)


def crop(rng, photo, smallest, off_centre):
    """Cut out a box of random shape and size. Returns the cut and its (x, y, width, height)."""
    height, width = photo.shape[:2]
    shape = pick_shape(rng)
    full_w, full_h = min(width, height * shape), min(height, width / shape)
    scale = rng.uniform(smallest, 1) ** 0.5
    w, h = max(64, int(full_w * scale)), max(64, int(full_h * scale))
    w, h = min(w, width), min(h, height)
    free_x, free_y = (width - w) / 2, (height - h) / 2
    reach_x, reach_y = min(free_x, off_centre * width), min(free_y, off_centre * height)
    x = int(round(free_x + rng.uniform(-reach_x, reach_x)))
    y = int(round(free_y + rng.uniform(-reach_y, reach_y)))
    return photo[y:y + h, x:x + w], (x, y, w, h)


def weather(rng, picture):
    """Wear that says nothing about the lens: softness, noise, colour, light and compression."""
    height, width = picture.shape[:2]
    if rng.random() < 0.5:  # The same softness for every lens, or blur would give the lens away.
        factor = rng.uniform(1.0, 2.4)
        across, updown = factor * rng.uniform(0.8, 1.25), factor * rng.uniform(0.8, 1.25)
        small = cv2.resize(picture, (max(16, int(width / max(1, across))), max(16, int(height / max(1, updown)))),
                           interpolation=cv2.INTER_AREA)
        picture = cv2.resize(small, (width, height), interpolation=cv2.INTER_LINEAR)
    out = picture.astype(np.float32)
    out *= rng.uniform(0.7, 1.3) * (1 + rng.uniform(-0.12, 0.12, 3)).astype(np.float32)
    if rng.random() < 0.5:
        out = (out - out.mean()) * rng.uniform(0.7, 1.35) + out.mean()
    if rng.random() < 0.3:
        out = 255 * np.clip(out / 255, 0, 1) ** rng.uniform(0.7, 1.5)
    if rng.random() < 0.1:
        out = np.repeat(out.mean(-1, keepdims=True), 3, -1)
    if rng.random() < 0.3:
        out += rng.normal(0, rng.uniform(1, 9), out.shape).astype(np.float32)
    out = np.clip(out, 0, 255).astype(np.uint8)
    if rng.random() < 0.4:
        _, packed = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(35, 95))])
        out = cv2.imdecode(packed, cv2.IMREAD_COLOR)
    return out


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
        return load(self.paths[i]), self.paths[i]

    def draw(self, rng):
        self.uses += 1
        if self.uses % 12 == 0:
            self.slots[int(rng.integers(len(self.slots)))] = self._open(int(rng.integers(len(self.paths))))
        return self.slots[int(rng.integers(len(self.slots)))]


class Mixer:
    """An endless stream of batches, made by threads. OpenCV frees the interpreter lock."""

    def __init__(self, sources, shares, batch, seed=0, threads=6, ahead=6):
        self.sources = sources  # name -> function(rng) -> (picture, (values, known))
        self.names = [n for n in shares if n in sources and shares[n] > 0]
        weights = np.array([shares[n] for n in self.names], float)
        self.weights, self.batch = weights / weights.sum(), batch
        self.queue, self.stop = queue.Queue(ahead), threading.Event()
        self.threads = [threading.Thread(target=self._work, args=(seed * 1000 + i,), daemon=True)
                        for i in range(threads)]
        for thread in self.threads:
            thread.start()

    def _work(self, seed):
        rng = np.random.default_rng(seed)
        while not self.stop.is_set():
            pictures, values, known = [], [], []
            for name in rng.choice(self.names, self.batch, p=self.weights):
                picture, (v, k) = self.sources[name](rng)
                picture, v = flip(rng, weather(rng, picture), v)
                pictures.append(picture)
                values.append(v)
                known.append(k)
            item = np.stack(pictures), np.stack(values), np.stack(known)
            while not self.stop.is_set():
                try:
                    self.queue.put(item, timeout=1)
                    break
                except queue.Full:
                    continue

    def __iter__(self):
        while True:
            yield self.queue.get(timeout=120)

    def close(self):
        self.stop.set()


def balanced_by_lens(rows, power=0.5):
    """Draw rare lenses more often, and prolific photographers less."""
    bins = [round(math.log(r["f35"]) * 6) for r in rows]
    lens = collections.Counter(bins)
    person = collections.Counter(r["grp"] for r in rows)
    weights = np.array([lens[b] ** -power * person[r["grp"]] ** -power for b, r in zip(bins, rows)])
    return np.cumsum(weights / weights.sum())


def draw(rng, cumulative) -> int:
    return min(int(np.searchsorted(cumulative, rng.random())), len(cumulative) - 1)

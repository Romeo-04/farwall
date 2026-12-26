"""Real photos with known answers, and what a reader makes of them.

The trainer, the export and the final test all use this file, so a score means the same thing in each.
"""

from __future__ import annotations

import itertools
import json
import pathlib

import cv2
import numpy as np

from . import data, metrics, reading, sources


RESULTS = pathlib.Path(__file__).parents[1] / "results"
STRETCHES = (1.0, 1.1, 1.2, 1.3)
MOST_EACH = 3  # Photos of one person in the final test, so nobody's style decides a score.


def final_test(root: pathlib.Path, practice=False) -> tuple[dict, pathlib.Path]:
    """The photos that every tool is asked about, and the folder for the results.

    The test photos are those that passed the hand check. For practice there are the validation photos.
    """
    lists = sources.gather(root)
    if practice:
        return dict(lens=lists["val"], stretch=lists["plain_val"], other=lists["val_other"]), RESULTS.parent / "runs" / "practice"
    kept = json.loads((RESULTS / "test-photos.json").read_text(encoding="utf8"))
    passed = {test: {p["id"] for p in kept[test]} for test in ("lens", "stretch")}
    return dict(lens=[r for r in lists["test"] if r["id"] in passed["lens"]],
                stretch=[r for r in lists["plain_test"] if r["id"] in passed["stretch"]], other=lists["test_other"]), RESULTS


def photo_of(root: pathlib.Path, row: dict) -> np.ndarray:
    """The larger copy, about 1,000 pixels wide: `scripts/fetch_exam_photos.py` says why.

    Open Images photos are listed with their labels, Wikimedia Commons ones with the lens.
    """
    return data.load(root / ("openimages" if "labels" in row else "commons") / "large" / f"{row['id']}.jpg")


def number_of(row: dict) -> int:
    return int(row["id"], 16) if "labels" in row else int(row["id"])


def stretched(photo: np.ndarray, number: int, stretch: float) -> np.ndarray:
    """A file cut from this photo and widened by `stretch`, the way photo programs do it.

    Its size is the same for every stretch, so the file itself says nothing.
    """
    height, width = photo.shape[:2]
    def cut(crop):
        w, h = round(width * crop.width), round(height * crop.height)
        x, y = (width - w) // 2, (height - h) // 2
        return photo[y:y + h, x:x + w]
    untouched = cut(metrics.matched_crop(width / height, number, 1.0))
    if stretch == 1:
        return untouched.copy()
    return cv2.resize(cut(metrics.matched_crop(width / height, number, stretch)), untouched.shape[1::-1],
                      interpolation=cv2.INTER_CUBIC)


def look_at_all(ask, photos, group=24) -> list[reading.Looks]:
    """Any number of photos, a few in memory at a time."""
    photos, out = iter(photos), []
    while some := list(itertools.islice(photos, group)):
        out += reading.look_twice(ask, some)
    return out


def answers(looks) -> list[reading.Answer]:
    return [reading.combine(one.first, one.second, one.parts) for one in looks]


def read_lenses(ask, root, rows):
    """The camera's own note in mm for each photo, and what the reader saw."""
    return np.array([r["f35"] for r in rows], float), look_at_all(ask, (photo_of(root, r) for r in rows))


def read_stretched(ask, root, rows, stretch: float):
    """The shape of each widened file, and what the reader saw."""
    shapes = []

    def files():
        for row in rows:
            picture = stretched(photo_of(root, row), number_of(row), stretch)
            shapes.append(picture.shape[1] / picture.shape[0])
            yield picture

    looks = look_at_all(ask, files())
    return np.array(shapes), looks


class Validation:
    """The same photos every time. Training keeps the version of the model that does best on them."""

    def __init__(self, root, lists):
        self.root, self.rows, self.pairs = root, lists["val"], lists["plain_val"]

    def errors(self, ask):
        """How far off lens and shape are, on a log scale, each with the spread the model gave.

        The lean of the shape is measured on the untouched photos and taken out of all of them.
        """
        truth, looks = read_lenses(ask, self.root, self.rows)
        said = answers(looks)
        lens = np.log([a.lens_mm for a in said]) - np.log(truth), np.array([a.lens_spread for a in said])
        true, twice, once, sure = {}, {}, {}, []
        for stretch in (1.0, 1.2):
            shapes, looks = read_stretched(ask, self.root, self.pairs, stretch)
            said = answers(looks)
            true[stretch], twice[stretch] = np.log(shapes / stretch), np.log([a.true_shape for a in said])
            once[stretch] = np.array([one.first[0, 1] for one in looks])
            sure.append([a.shape_spread for a in said])

        def off(read):
            lean = metrics.lean(true[1.0], read[1.0])
            return {stretch: true[stretch] - metrics.straighten(read[stretch], lean) for stretch in true}, lean
        twice, lean = off(twice)
        return truth, lens, (twice, np.concatenate(sure)), off(once)[0], lean

    def grade(self, ask) -> dict:
        truth, (lens, lens_spread), (off, shape_spread), once, lean = self.errors(ask)
        miss, wide = np.exp(np.abs(lens)) - 1, truth <= 20
        shape = np.concatenate([off[1.0], off[1.2]])
        few = {row["id"] for row in sources.few_each(self.rows, MOST_EACH)}
        return dict(lens_miss=float(np.median(miss)), few_each_miss=float(np.median(miss[[row["id"] in few for row in self.rows]])),
                    even_miss=metrics.even_miss(np.exp(lens) * truth, truth),
                    within_25=float((miss <= 0.25).mean()),
                    wide_rank=metrics.ranking(-(lens + np.log(truth))[wide], -(lens + np.log(truth))[~wide]),
                    lens_lean=float(np.median(lens)),
                    stretch_rank=metrics.ranking(off[1.2] + np.log(1.2), off[1.0]),
                    stretch_rank_once=metrics.ranking(once[1.2] + np.log(1.2), once[1.0]),
                    shape_lean=lean["slope"], shape_miss=float(np.median(np.abs(shape))),
                    lens_cover=metrics.coverage(lens, metrics.half_width(lens_spread, 0.8)),
                    shape_cover=metrics.coverage(shape, metrics.half_width(shape_spread, 0.8)))

    def grade_parts(self, ask, group=24) -> dict:
        """For a reader of nothing but shapes, which has no first look.

        It sees the parts that would look natural if the file was untouched, and must notice when they do not.
        """
        whole, middle = {}, {}
        for stretch in (1.0, 1.2):
            rows = []
            for i in range(0, len(self.pairs), group):
                files = [reading.copy_of(stretched(photo_of(self.root, r), number_of(r), stretch)) for r in self.pairs[i:i + group]]
                rows.append(ask(np.stack([reading.cut(f, part) for f in files for part in reading.natural_parts(f.shape[1] / f.shape[0])])))
            rows = np.concatenate(rows).reshape(len(self.pairs), len(reading.PLACES), -1)
            whole[stretch] = [reading.average(mine[:, 0], mine[:, 1])[0] for mine in rows]
            middle[stretch] = rows[:, 0, 0]
        # A widened room looks narrower than it should: its true shape reads low.
        ranks = [metrics.ranking(np.negative(read[1.2]), np.negative(read[1.0])) for read in (whole, middle)]
        return dict(score=1 - ranks[0], stretch_rank=ranks[0], stretch_rank_middle=ranks[1])

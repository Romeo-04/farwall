"""How answers are scored. Used while training and in the final test."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


def ranking(hits, misses) -> float:
    """Chance that a random hit scores above a random miss. 0.5 is a coin flip, 1.0 is perfect."""
    hits, misses = np.asarray(hits, float), np.asarray(misses, float)
    above = (hits[:, None] > misses[None, :]).mean()
    ties = (hits[:, None] == misses[None, :]).mean()
    return float(above + ties / 2)


def miss(guess, truth) -> np.ndarray:
    """How far off, as a share. Twice as long and half as long both count as 100%."""
    return np.exp(np.abs(np.log(np.asarray(guess, float) / np.asarray(truth, float)))) - 1


# The four kinds of lens in room photos, by their longest in mm.
KINDS = {"very wide": 20, "wide": 24.5, "normal": 30, "long": math.inf}


def miss_by_kind(guess, truth) -> dict[str, tuple[float, int]]:
    """The typical miss for each kind of lens, and how many photos it comes from."""
    kind, each = np.searchsorted(list(KINDS.values()), np.asarray(truth, float)), miss(guess, truth)
    return {name: (float(np.median(each[kind == k])), int((kind == k).sum())) for k, name in enumerate(KINDS) if (kind == k).any()}


def even_miss(guess, truth) -> float:
    """The typical miss for each kind of lens, averaged. Most photos come from a phone's main camera, so a tool
    that always says 26 mm has a small typical miss. Here it does not."""
    return float(np.mean([median for median, _ in miss_by_kind(guess, truth).values()]))


def lean(truth, answer) -> dict:
    """An unsure reader stays close to the usual answer: it moves by `slope` when the truth moves by 1."""
    slope, shift = np.polyfit(truth, answer, 1)
    return dict(slope=float(slope), shift=float(shift))


def straighten(answer, lean: dict):
    return (answer - lean["shift"]) / lean["slope"]


def half_width(spread, share: float):
    """Half the width of the range that holds `share` of a Laplace distribution."""
    return np.asarray(spread, float) * -math.log(1 - share)


def coverage(error, half) -> float:
    """The share of photos whose true value lies inside the range, given half its width."""
    return float((np.abs(np.asarray(error, float)) <= np.asarray(half, float)).mean())


def range_factor(error, spread, share: float) -> float:
    """Half a range is the model's spread times this. It then holds the truth `share` of the time."""
    return float(np.quantile(np.abs(np.asarray(error, float)) / np.asarray(spread, float), share))


def interval(statistic, *columns, groups, seed=0, rounds=2000) -> tuple[float, float]:
    """95% interval for a statistic, drawing whole photographers rather than single photos."""
    columns = [np.asarray(c) for c in columns]
    groups = np.asarray(groups)
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    rng = np.random.default_rng(seed)
    drawn = []
    for _ in range(rounds):
        pick = np.concatenate([members[i] for i in rng.integers(0, len(members), len(members))])
        value = statistic(*(c[pick] for c in columns))
        if np.isfinite(value):
            drawn.append(value)
    low, high = np.percentile(drawn, [2.5, 97.5])
    return float(low), float(high)


@dataclass(frozen=True)
class Crop:
    """A centred cut, as shares of the photo's width and height, saved as a file of another shape."""

    width: float
    height: float
    true_shape: float
    file_shape: float


def matched_crop(photo_shape: float, photo_id: int, stretch: float) -> Crop:
    """Cut a photo so that its file has a set shape whether or not it was stretched.

    The file shape depends only on the photo, so it says nothing about the stretch.
    """
    rng = np.random.default_rng(photo_id)
    file_shape = float(np.exp(rng.uniform(math.log(1.2), math.log(1.8))))
    if photo_shape < 1:
        file_shape = 1 / file_shape
    true_shape = file_shape / stretch
    width = min(1.0, true_shape / photo_shape)
    height = min(1.0, photo_shape / true_shape)
    return Crop(width, height, true_shape, file_shape)

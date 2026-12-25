import json
import math
import pathlib

import numpy as np
import pytest

from farwall import data, geometry as g, reading
from farwall.model import OUTPUTS


SHARED = json.loads((pathlib.Path(__file__).parents[2] / "contract" / "look-cases.json").read_text(encoding="utf8"))


@pytest.mark.parametrize("case", SHARED["cases"], ids=lambda c: f"{c['width']}x{c['height']}")
def test_shared_examples(case):
    parts = reading.natural_parts(case["guess"])
    assert [list(reading.pixels(p, case["width"], case["height"])) for p in parts] == case["pixels"]
    assert vars(reading.combine(case["first"], case["second"], parts)) == pytest.approx(case["answer"])


def test_large_photos_are_brought_down_to_the_shared_sizes():
    for case in SHARED["copies"]:
        assert list(reading.copy_size(*case["size"])) == case["copy"]


def row(lens_mm=24.0, shape=1.5, spread=0.1, room=3.0):
    values = dict(lens=math.log(lens_mm) - data.LENS_CENTRE, shape=math.log(shape), room=room,
                  lens_spread=spread, shape_spread=spread)
    return np.array([values.get(name, 0.0) for name in OUTPUTS])


@pytest.mark.parametrize("true_shape", [0.5, 0.75, 9 / 7, 1.5, 2.4])
def test_parts_look_natural_when_the_first_look_was_right(true_shape):
    for part in reading.natural_parts(true_shape):
        assert true_shape * part.width / part.height == pytest.approx(reading.NATURAL)
        assert part.x >= 0 and part.y >= 0
        assert part.x + part.width <= 1 + 1e-9 and part.y + part.height <= 1 + 1e-9


def test_a_part_from_the_middle_gives_the_lens_of_the_whole_photo():
    whole = g.View.from_lens(17, 1.6)
    part = reading.natural_parts(1.6)[0]
    seen = g.View(whole.tan_x * part.width, whole.tan_y * part.height)
    assert reading.whole_from_part(seen.lens_mm, seen.true_shape, part) == pytest.approx((17, 1.6))


def exact(photo_view, parts):
    """What a perfect model would answer for a photo and its parts."""
    first = [row(photo_view.lens_mm, photo_view.true_shape)] * 2
    second = []
    for part in parts:
        seen = g.View(photo_view.tan_x * part.width, photo_view.tan_y * part.height)
        second.append(row(seen.lens_mm, seen.true_shape))
    return first, second


def test_perfect_answers_give_a_perfect_reading():
    view = g.View.from_lens(15, 1.42)
    parts = reading.natural_parts(1.6)  # The first look may be a little off.
    result = reading.combine(*exact(view, parts), parts)
    assert (result.lens_mm, result.true_shape) == pytest.approx((15, 1.42))
    assert result.room == pytest.approx(1 / (1 + math.exp(-3)))


ABOUT = dict(lean=dict(slope=0.8, shift=0.05), range=dict(lens=1.5, shape=1.2), room_at_least=0.7,
             verdict=dict(wider=1.4, narrower=-1.6))


def settled(file_shape, true_shape=1.4, spread=0.1, room=0.9):
    leaning = math.exp(0.05 + 0.8 * math.log(true_shape))
    return reading.settle(reading.Answer(20.0, 0.1, leaning, spread, room), file_shape, ABOUT)


def test_a_reading_takes_the_lean_out_before_it_looks_at_the_file():
    result = settled(file_shape=1.4 * 1.2)
    assert result.true_shape.value == pytest.approx(1.4)
    assert result.stretch.value == pytest.approx(1.2)
    assert math.log(result.lens.high / 20) == math.log(20 / result.lens.low) == pytest.approx(0.15)
    # A narrower room means a longer stretch.
    assert result.stretch.low == pytest.approx(1.4 * 1.2 / result.true_shape.high)


@pytest.mark.parametrize("stretch, spread, verdict", [(1.0, 0.1, "natural"), (1.2, 0.1, "wider"), (0.8, 0.1, "narrower"),
                                                      (1.2, 0.2, "natural"), (1.12, 0.1, "natural")])
def test_a_verdict_must_be_sure_enough_for_this_photo(stretch, spread, verdict):
    assert settled(1.4 * stretch, spread=spread).verdict == verdict


def test_a_picture_that_is_no_room_is_known():
    assert settled(1.4).is_room and not settled(1.4, room=0.5).is_room


def test_a_sure_answer_counts_for_more_than_an_unsure_one():
    value, spread = reading.average([0.0, 1.0], [0.1, 0.4])
    assert value == pytest.approx(0.2)
    assert 0.1 < spread < 0.4


def test_the_shape_of_the_file_changes_nothing():
    """The same picture saved wide and narrow must reach the model as the same pixels."""
    rng = np.random.default_rng(0)
    small = rng.integers(0, 255, (56, 72, 3), np.uint8)
    seen = []

    def ask(pictures):
        seen.append(pictures.astype(int))
        return np.stack([row(20, 1.3)] * len(pictures))

    made = [np.kron(small, np.ones((up, across, 1), np.uint8)) for up, across in ((8, 8), (8, 12))]
    answers = [reading.read(ask, [photo])[0] for photo in made]
    assert answers[0] == answers[1]
    assert np.abs(seen[0] - seen[2]).max() == 0  # The whole photo.
    assert np.abs(seen[1] - seen[3]).mean() < 6  # Its parts, cut on whole pixels.


def test_a_large_photo_reaches_the_model_like_its_small_copy():
    rng = np.random.default_rng(3)
    small = np.kron(rng.integers(0, 255, (96, 128, 3), np.uint8), np.ones((8, 8, 1), np.uint8))
    seen = []

    def ask(pictures):
        seen.append(pictures.astype(int))
        return np.stack([row(20, 1.3)] * len(pictures))

    assert small.shape[:2] == (768, 1024)
    reading.read(ask, [small])
    reading.read(ask, [np.kron(small, np.ones((3, 3, 1), np.uint8))])
    assert all(np.abs(a - b).max() <= 1 for a, b in zip(seen[:2], seen[2:]))


def test_many_photos_are_read_like_single_ones():
    rng = np.random.default_rng(1)
    photos = [rng.integers(0, 255, size, np.uint8) for size in ((300, 500, 3), (640, 420, 3), (240, 240, 3))]

    def ask(pictures):
        level = pictures.reshape(len(pictures), -1).mean(1) / 255
        return np.stack([row(18 + 10 * v, 1 + v) for v in level])

    together = reading.read(ask, photos)
    assert together == [reading.read(ask, [photo])[0] for photo in photos]

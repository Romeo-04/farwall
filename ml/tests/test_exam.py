"""The exam must be fair: a stretched file may differ from an untouched one in its picture only."""

import numpy as np
import pytest

from farwall import exam, geometry as g, metrics


def panorama():
    """A made-up round room: stripes, so that every direction looks different."""
    y, x = np.mgrid[0:600, 0:1200]
    return np.dstack([127 + 120 * np.sin(x / 1200 * 2 * np.pi * k + y / 90) for k in (5, 8, 13)]).astype(np.uint8)


@pytest.mark.parametrize("size", [(512, 384), (384, 512), (512, 288)])
def test_every_stretch_gives_a_file_of_the_same_size(size):
    photo = np.random.default_rng(0).integers(0, 255, (size[1], size[0], 3), np.uint8)
    files = [exam.stretched(photo, 7, s) for s in (1.0, 1.1, 1.2, 1.3)]
    assert len({f.shape for f in files}) == 1


def test_a_stretched_file_really_is_that_much_wider():
    """A file widened by 20% equals the picture of a camera that sees 20% less across."""
    room, photo_view = panorama(), g.View.from_lens(20, 4 / 3)
    photo = g.look(room, photo_view, size=(960, 720))
    crop = metrics.matched_crop(4 / 3, 3, 1.2)
    file = exam.stretched(photo, 3, 1.2)
    seen = g.View(photo_view.tan_x * crop.width, photo_view.tan_y * crop.height)
    straight = g.look(room, seen, size=file.shape[1::-1])
    assert file.shape[1] / file.shape[0] / seen.true_shape == pytest.approx(1.2, rel=0.01)
    assert np.abs(file.astype(int) - straight.astype(int)).mean() < 4
    # And the untouched file of the same photo is another picture.
    assert np.abs(exam.stretched(photo, 3, 1.0).astype(int) - straight.astype(int)).mean() > 12


def test_a_reader_of_shapes_is_graded_by_the_parts_it_sees(monkeypatch):
    """Colours that say where in the photo they are let a reader work out the true shape of any part."""
    across, down = np.meshgrid(np.linspace(0, 255, 960), np.linspace(0, 255, 720))
    photo = np.dstack([across, down, across]).astype(np.uint8)
    monkeypatch.setattr(exam, "photo_of", lambda root, row: photo)
    check = exam.Validation(None, dict(val=[], plain_val=[dict(id=i) for i in range(5)]))

    def perfect(pictures):
        wide, high = (np.ptp(pictures[..., colour].astype(float), axis=(1, 2)) for colour in (0, 1))
        return np.stack([np.log(wide * 960 / (high * 720)), np.ones(len(pictures))], 1)

    def blind(pictures):
        return np.tile([0.25, 1.0], (len(pictures), 1))

    assert check.grade_parts(perfect, group=2) == dict(score=0, stretch_rank=1, stretch_rank_middle=1)
    assert check.grade_parts(blind) == dict(score=0.5, stretch_rank=0.5, stretch_rank_middle=0.5)


def test_nobody_counts_for_more_than_three_photos(monkeypatch):
    """One photographer with many easy photos makes every reader look good. The final test does not allow that."""
    busy, others = [dict(id=i, grp="busy") for i in range(20)], [dict(id=20 + i, grp=f"person {i}") for i in range(10)]
    check = exam.Validation(None, dict(val=busy + others, plain_val=[]))
    off, lens = {1.0: np.zeros(4), 1.2: np.ones(4)}, np.log([1.01] * 20 + [1.2] * 10)
    monkeypatch.setattr(check, "errors", lambda ask: (np.resize([13.0, 22, 27, 50], 30), (lens, np.ones(30)), (off, np.ones(8)), off, dict(slope=1.0)))
    marks = check.grade(None)
    assert marks["lens_miss"] == pytest.approx(0.01) and marks["few_each_miss"] == pytest.approx(0.2)

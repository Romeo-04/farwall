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

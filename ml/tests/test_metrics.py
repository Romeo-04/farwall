"""The scoring rules, checked on small examples worked out by hand."""

import numpy as np
import pytest

from farwall import metrics as m


def test_ranking_score_counts_pairs_in_the_right_order():
    # Pairs (hit, miss): (3,1) right, (3,2) right, (2,1) right, (2,2) tie = half. 3.5 of 4.
    assert m.ranking(hits=[3, 2], misses=[1, 2]) == pytest.approx(3.5 / 4)


def test_ranking_score_is_half_when_the_groups_are_the_same():
    assert m.ranking([1, 2, 3], [1, 2, 3]) == pytest.approx(0.5)


def test_miss_is_the_same_whether_the_guess_is_too_long_or_too_short():
    # Guessing 20 for 10 and 10 for 20 are both off by a factor of two.
    np.testing.assert_allclose(m.miss([20, 10], [10, 20]), [1.0, 1.0])


def test_miss_of_ten_percent():
    assert m.miss([11], [10])[0] == pytest.approx(0.10)


def test_range_factor_makes_the_stated_share_hold_the_truth():
    rng = np.random.default_rng(1)
    spread = np.full(4000, 0.1)
    # The model is twice as unsure as it admits, so its 80% range must be twice as wide.
    error = rng.laplace(0, 0.2, 4000)
    factor = m.range_factor(error, spread, share=0.8)
    assert factor == pytest.approx(2 * m.half_width(1, 0.8), rel=0.05)
    assert m.coverage(error, spread * factor) == pytest.approx(0.8, abs=0.01)


def test_bootstrap_keeps_photos_of_one_photographer_together():
    values = np.array([0.0, 0.0, 0.0, 1.0])
    low, high = m.interval(np.median, values, groups=["a", "a", "a", "b"], seed=0)
    assert (low, high) == (0.0, 1.0)


def test_matched_shapes_give_nothing_away():
    """Both groups get the same file shapes, so a tool that only looks at the file scores 0.5."""
    crops = [m.matched_crop(photo_shape=s, photo_id=i, stretch=k) for i, s in enumerate([4 / 3, 1.5, 0.75])
             for k in (1.0, 1.2)]
    untouched, widened = crops[0::2], crops[1::2]
    for a, b in zip(untouched, widened):
        assert a.file_shape == b.file_shape
        assert a.file_shape / a.true_shape == pytest.approx(1.0)
        assert b.file_shape / b.true_shape == pytest.approx(1.2)
        for c in (a, b):
            assert 0 < c.width <= 1 and 0 < c.height <= 1
            assert max(c.width, c.height) == pytest.approx(1.0)
    assert m.ranking([c.file_shape for c in widened], [c.file_shape for c in untouched]) == 0.5

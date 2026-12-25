"""Are the answers on the training sheet true?

The test world is a 360 degree picture whose pixels hold their own direction in space. Any picture
made from it carries enough to work out which camera took it, without trusting the code under test.
"""

import math

import numpy as np
import pytest

from farwall import data, geometry as g


def direction_panorama(height=400):
    lon = np.radians((np.arange(2 * height) + 0.5) / (2 * height) * 360 - 180)[None, :]
    lat = np.radians((np.arange(height) + 0.5) / height * 180 - 90)[:, None]
    rays = np.broadcast_arrays(np.cos(lat) * np.sin(lon), np.sin(lat) + 0 * lon, np.cos(lat) * np.cos(lon))
    return np.stack(rays, -1).astype(np.float32)


def camera_from(picture):
    """Solve for the camera: direction ~ H (u, v, 1), and H^T H depends on the lens alone."""
    height, width = picture.shape[:2]
    rows, columns = np.meshgrid(np.linspace(8, height - 9, 9).astype(int),
                                np.linspace(8, width - 9, 9).astype(int), indexing="ij")
    lines = []
    for r, c in zip(rows.ravel(), columns.ravel()):
        p = np.array([(c + 0.5) / width * 2 - 1, (r + 0.5) / height * 2 - 1, 1])
        x, y, z = picture[r, c] / np.linalg.norm(picture[r, c])
        lines += [np.r_[0 * p, -z * p, y * p], np.r_[z * p, 0 * p, -x * p]]
    h = np.linalg.svd(np.array(lines))[2][-1].reshape(3, 3)
    # H^T H = K^-T K^-1 up to scale, and its Cholesky factor is K^-1.
    inverse = np.linalg.cholesky(h.T @ h).T
    inverse /= inverse[2, 2]
    return g.View(abs(inverse[0, 0]), abs(inverse[1, 1]))


def check(picture, values, known, lens_known=True):
    camera = camera_from(picture)
    assert math.exp(values[1]) == pytest.approx(camera.true_shape, rel=0.01)
    assert known[1] == 1 and known[0] == lens_known
    if lens_known:
        assert math.exp(values[0] + data.LENS_CENTRE) == pytest.approx(camera.lens_mm, rel=0.01)


@pytest.fixture(scope="module")
def world():
    return direction_panorama()


@pytest.fixture(scope="module")
def world_at_every_size(world):
    return data.levels(world)


@pytest.mark.parametrize("seed", range(12))
def test_views_of_a_panorama_carry_the_true_lens_and_shape(world_at_every_size, seed):
    picture, (values, known) = data.from_panorama(np.random.default_rng(seed), world_at_every_size, natural=seed % 2 == 1)
    check(picture, values, known)


@pytest.mark.parametrize("seed", range(24))
def test_photos_with_a_known_lens_keep_true_answers_when_cut_or_reframed(world, seed):
    rng = np.random.default_rng(seed)
    lens, shape = float(rng.uniform(13, 28)), float(rng.choice([4 / 3, 1.5, 0.75]))
    size = (900, round(900 / shape)) if shape > 1 else (round(900 * shape), 900)
    photo = g.look(world, g.View.from_lens(lens, shape), yaw=30, pitch=-5, size=size)
    picture, (values, known) = data.from_known_lens(rng, photo, lens, natural=seed % 2 == 1)
    check(picture, values, known)


@pytest.mark.parametrize("seed", range(12))
def test_plain_photos_teach_the_shape_and_admit_the_lens_is_unknown(world, seed):
    rng = np.random.default_rng(seed)
    photo = g.look(world, g.View.from_lens(24, 1.5), size=(900, 600))
    picture, (values, known) = data.from_plain_photo(rng, photo, natural=seed % 2 == 1)
    check(picture, values, known, lens_known=False)


def test_pictures_for_the_second_look_have_nearly_the_shape_of_the_frame():
    rng, frame = np.random.default_rng(1), g.FRAME[0] / g.FRAME[1]
    off = {natural: np.array([math.log(data.pick_shape(rng, natural) / frame) for _ in range(4000)]) for natural in (True, False)}
    assert abs(off[True].mean()) < 0.02 and off[True].std() == pytest.approx(data.NEARLY, abs=0.01)
    # The others have any shape: as many between 0.5 and 0.7 as between 1.5 and 2.1.
    low, high = (np.mean((np.exp(off[False]) * frame > a) & (np.exp(off[False]) * frame < 1.4 * a)) for a in (0.5, 1.5))
    assert low == pytest.approx(high, abs=0.03) and low > 0.18


def softer_across(picture):
    """How much softer a picture is from left to right than from top to bottom, on a log scale."""
    grey = picture.astype(float).mean(2)
    return math.log(np.abs(np.diff(grey, axis=0)).mean() / np.abs(np.diff(grey, axis=1)).mean())


@pytest.mark.parametrize("natural", [False, True])
@pytest.mark.parametrize("source", ["plain", "known", "panorama"])
def test_the_pixels_of_a_photo_do_not_give_its_shape_away(source, natural):
    """Pure noise shows no room. If its softness follows the shape, the model could read that and skip the room."""
    rng = np.random.default_rng(5)
    noise = rng.integers(0, 255, (342, 512, 3), np.uint8)
    around = data.levels(rng.integers(0, 255, (960, 1920, 3), np.uint8))
    make = {"plain": lambda: data.from_plain_photo(rng, noise, natural),
            "known": lambda: data.from_known_lens(rng, noise, 20, natural),
            "panorama": lambda: data.from_panorama(rng, around, natural)}[source]
    made = [make() for _ in range(400)]
    softness = [softer_across(data.save(rng, picture)) for picture, _ in made]
    slope = np.polyfit([values[1] for _, (values, _) in made], softness, 1)[0]
    assert abs(slope) < 0.17  # It was -0.37 when cuts went into the frame straight away.


def test_a_flip_reverses_the_lean_and_nothing_else():
    picture = np.arange(24).reshape(2, 4, 3)
    values = np.array([1, 2, 3, 4, 1], np.float32)
    always = type("Rng", (), {"random": lambda self: 0.0})()
    flipped, after = data.flip(always, picture, values)
    np.testing.assert_array_equal(flipped, picture[:, ::-1])
    np.testing.assert_array_equal(after, [1, 2, 3, -4, 1])


def test_one_photographer_never_lands_in_two_splits():
    names = [f"person {i}" for i in range(3000)]
    share = np.mean([data.split_of(n) == "test" for n in names])
    assert share == pytest.approx(0.24, abs=0.03)
    assert all(data.split_of(n) == data.split_of(n) for n in names)

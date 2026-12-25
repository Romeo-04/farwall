"""The formulas, checked against published lens tables and against rays whose angle is known."""

import base64
import json
import math
import pathlib

import numpy as np
import pytest

from farwall import geometry as g

CASES = json.loads((pathlib.Path(__file__).parents[2] / "contract" / "geometry-cases.json").read_text())


@pytest.mark.parametrize("case", CASES["lens_to_view"], ids=lambda c: f"{c['lens_mm']}mm-{c['shape']:.2f}")
def test_view_angles_match_published_lens_tables(case):
    view = g.View.from_lens(case["lens_mm"], case["shape"])
    assert view.across_deg == pytest.approx(case["across_deg"], abs=0.06)
    assert view.updown_deg == pytest.approx(case["updown_deg"], abs=0.06)
    assert view.diagonal_deg == pytest.approx(case["diagonal_deg"], abs=0.06)
    assert view.lens_mm == pytest.approx(case["lens_mm"])
    assert view.true_shape == pytest.approx(case["shape"])


@pytest.mark.parametrize("case", CASES["stretch"], ids=lambda c: c["about"])
def test_stretch(case):
    assert g.stretch(case["file_shape"], case["true_shape"]) == pytest.approx(case["stretch"])


@pytest.mark.parametrize("case", CASES["depth_factor"], ids=lambda c: c["about"])
def test_depth_factor(case):
    assert g.depth_factor(case["lens_mm"]) == pytest.approx(case["factor"])


def angle_panorama(height=512):
    """A 360 degree picture whose pixels hold their own longitude and latitude in degrees."""
    lon = (np.arange(2 * height) + 0.5) / (2 * height) * 360 - 180
    lat = (np.arange(height) + 0.5) / height * 180 - 90
    return np.stack(np.broadcast_arrays(lon[None, :], lat[:, None]), -1).astype(np.float32)


@pytest.mark.parametrize("lens,shape", [(13, 4 / 3), (26, 4 / 3), (24, 1.5), (24, 2 / 3)])
def test_a_level_view_of_a_panorama_ends_at_the_lens_angle(lens, shape):
    view = g.View.from_lens(lens, shape)
    picture = g.look(angle_panorama(), view, size=(401, 301))
    middle = picture[150]
    # Half a pixel in from the edge, so allow half a degree.
    assert middle[-1, 0] == pytest.approx(view.across_deg / 2, abs=0.5)
    assert middle[0, 0] == pytest.approx(-view.across_deg / 2, abs=0.5)
    assert picture[-1, 200, 1] == pytest.approx(view.updown_deg / 2, abs=0.5)
    assert picture[150, 200] == pytest.approx([0, 0], abs=0.3)


def test_turning_and_tilting_moves_the_centre():
    view = g.View.from_lens(26, 4 / 3)
    centre = g.look(angle_panorama(), view, yaw=40, pitch=15, size=(401, 301))[150, 200]
    # Positive pitch looks up. Rows count downward, so up is a negative latitude here.
    assert centre == pytest.approx([40, -15], abs=0.3)


def test_the_output_does_not_depend_on_a_sideways_stretch():
    """The heart of the method: squeezing to one frame removes a stretch completely."""
    rng = np.random.default_rng(0)
    photo = (rng.random((60, 80, 3)) * 255).astype(np.uint8).repeat(8, 0).repeat(8, 1)
    stretched = photo.repeat(2, axis=1)
    np.testing.assert_allclose(g.squeeze(photo), g.squeeze(stretched), atol=1)


def test_a_photo_can_be_reframed_into_a_longer_lens():
    """Take a 16 mm view, cut a 28 mm view out of it, and compare with the 28 mm view itself."""
    pano = angle_panorama(1024)
    wide, tight = g.View.from_lens(16, 1.5), g.View.from_lens(28, 4 / 3)
    photo = g.look(pano, wide, yaw=10, pitch=5, size=(1500, 1000))
    cut = g.reframe(photo, wide, tight, yaw=12, pitch=-6, size=(200, 150))
    assert cut is not None
    # The angle between the two corner rays is the same whichever way the camera points.
    ray = lambda p: np.array([math.cos(math.radians(p[1])) * math.sin(math.radians(p[0])),
                              math.sin(math.radians(p[1])),
                              math.cos(math.radians(p[1])) * math.cos(math.radians(p[0]))])
    corner = math.degrees(math.acos(ray(cut[0, 0]) @ ray(cut[-1, -1])))
    assert corner == pytest.approx(tight.diagonal_deg, abs=0.7)


def test_a_reframe_that_leaves_the_photo_is_refused():
    photo = np.zeros((100, 150, 3), np.uint8)
    tight, wide = g.View.from_lens(28, 1.5), g.View.from_lens(16, 1.5)
    assert g.reframe(photo, tight, wide, size=(30, 20)) is None


SQUEEZED = json.loads((pathlib.Path(__file__).parents[2] / "contract" / "squeeze-cases.json").read_text())


@pytest.mark.parametrize("case", SQUEEZED["cases"], ids=lambda c: c["name"])
def test_squeeze_still_gives_the_shared_examples(case):
    photo = np.frombuffer(base64.b64decode(case["rgba"]), np.uint8).reshape(case["height"], case["width"], 4)[..., :3]
    frame = tuple(SQUEEZED["frame"])
    expected = np.frombuffer(base64.b64decode(case["rgb_squeezed"]), np.uint8).reshape(frame[1], frame[0], 3)
    assert np.array_equal(g.squeeze(photo, frame), expected)

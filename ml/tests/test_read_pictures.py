"""The numbers that the site shows for its own pictures come from the model that the site runs."""

import json

import pytest

import read_pictures
from farwall import served


def test_the_file_holds_what_the_exported_model_says_today():
    written = json.loads(read_pictures.READINGS.read_text("utf8"))
    again = read_pictures.readings()
    assert written["model"] == json.loads((served.CONTRACT / "model.json").read_text("utf8"))["sha256"]
    assert list(written["examples"]) == list(again["examples"])
    for old, new in zip(written["examples"].values(), again["examples"].values()):
        assert (old["verdict"], old["is_room"]) == (new["verdict"], new["is_room"])
        for key in ("lens", "true_shape", "stretch", "file_shape", "first_shape"):
            assert old[key] == pytest.approx(new[key], rel=2e-3)

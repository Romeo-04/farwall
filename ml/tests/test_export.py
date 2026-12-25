"""The exported file must say the same as the trained model, and be small enough for a web page."""

import dataclasses
import hashlib
import json

import numpy as np
import pytest
import torch

from farwall import data, export, geometry as g, reading, served
from farwall.model import OUTPUTS, Reader
from farwall.train import answers


@pytest.fixture(scope="module")
def reader():
    torch.manual_seed(0)
    made = Reader("mobilenetv4_conv_small", pretrained=False)
    torch.nn.init.normal_(made.head[-1].weight, std=0.02)  # A new model answers zero to everything.
    return made.eval()


@pytest.fixture(scope="module")
def file(reader):
    return export.to_onnx(reader)


def test_the_file_says_what_the_model_says(reader, file):
    pictures = np.random.default_rng(0).integers(0, 255, (3, g.FRAME[1], g.FRAME[0], 3), np.uint8)
    want, got = answers(reader, "cpu")(pictures), served.open_model(file, threads=2)(pictures)
    assert got.shape == (3, len(OUTPUTS))
    assert np.abs(want).max() > 0.05
    np.testing.assert_allclose(got, want, rtol=0.01)


def test_the_file_holds_two_bytes_per_number(reader, file):
    numbers = sum(p.numel() for p in reader.parameters())
    assert 1.98 * numbers < len(file) < 2.1 * numbers


described = pytest.mark.skipif(not (served.CONTRACT / "farwall.onnx").exists(), reason="no model exported yet")


@described
def test_the_description_belongs_to_the_file():
    about = json.loads((served.CONTRACT / "model.json").read_text(encoding="utf8"))
    model = (served.CONTRACT / about["file"]).read_bytes()
    assert hashlib.sha256(model).hexdigest() == about["sha256"]
    assert len(model) == about["bytes"] <= 10_000_000
    assert (tuple(about["frame"]), tuple(about["outputs"])) == (g.FRAME, OUTPUTS)
    assert np.log(about["lens_centre_mm"]) == pytest.approx(data.LENS_CENTRE)


@described
def test_the_examples_still_give_the_same_reading():
    import base64
    ask = served.open_model(served.CONTRACT / "farwall.onnx", threads=2)
    about = json.loads((served.CONTRACT / "model.json").read_text(encoding="utf8"))
    for case in json.loads((served.CONTRACT / "reading-cases.json").read_text(encoding="utf8"))["cases"]:
        rgba = np.frombuffer(base64.b64decode(case["rgba"]), np.uint8).reshape(case["height"], case["width"], 4)
        answer = reading.read(ask, [rgba[..., 2::-1]])[0]
        assert vars(answer) == pytest.approx(case["answer"], rel=1e-3)
        for shown in case["readings"]:
            again = dataclasses.asdict(reading.settle(answer, shown["file_shape"], about))
            assert again.pop("verdict") == shown["verdict"]
            for name, value in again.items():
                assert value == pytest.approx(shown[name], rel=1e-3)

import io
import json
import pathlib

import pytest
from PIL import Image

from farwall import lensnote

SHEET = json.loads((pathlib.Path(__file__).parents[2] / "contract" / "lens-note-cases.json").read_text(encoding="utf8"))


@pytest.mark.parametrize("case", SHEET["cases"], ids=lambda c: c["name"])
def test_lens_follows_from_what_the_camera_wrote(case):
    lens = lensnote.lens_from_fields(case["fields"])
    if case["lens_mm"] is None:
        assert lens is None
    else:
        assert lens == pytest.approx(case["lens_mm"], abs=SHEET["tolerance_mm"])


def photo_with(fields, size=(1200, 800)):
    exif = Image.Exif()
    exif[0x0110] = fields.get("Model", "")
    exif[0x8825] = {1: "N", 2: (52.0, 30.0, 0.0)}  # a place, which must never be kept
    inside = exif.get_ifd(0x8769)
    for name, tag in lensnote.TAGS.items():
        if name in fields:
            inside[tag] = fields[name]
    out = io.BytesIO()
    Image.new("RGB", size, "white").save(out, "JPEG", exif=exif, quality=95)
    return out.getvalue()


def test_reads_the_note_from_the_first_bytes_of_a_file():
    whole = photo_with({"FocalLengthIn35mmFilm": 13, "FocalLength": 2.22, "Model": "iPhone 15"})
    note = lensnote.read(whole[:3000])
    assert note["lens_mm"] == 13 and note["camera"] == "iPhone 15"
    assert (note["width"], note["height"]) == (1200, 800)


def test_keeps_no_place_and_no_owner():
    note = lensnote.read(photo_with({"FocalLengthIn35mmFilm": 26, "FocalLength": 6.0, "Model": "iPhone 15"}))
    assert set(note) == {"lens_mm", "focal_mm", "camera", "software", "zoom", "width", "height"}


def test_a_file_without_a_note_or_that_is_not_a_photo():
    plain = io.BytesIO()
    Image.new("RGB", (40, 30)).save(plain, "JPEG")
    assert lensnote.read(plain.getvalue())["lens_mm"] is None
    assert lensnote.read(b"<html>gone</html>") is None


def test_the_shared_example_photo_reads_the_same_as_in_the_browser():
    note = lensnote.read((pathlib.Path(__file__).parents[2] / "contract" / "photo-with-note.jpg").read_bytes())
    assert (note["lens_mm"], note["camera"], note["software"]) == (13, "Example Phone 1", "Example 1.0")

"""Make the shared examples that are too long to type: a photo with a camera note, squeezed pictures, two looks.

    ml/.venv/Scripts/python ml/scripts/make_contract.py

Everything in them is made up. The other examples in `contract/` are typed by hand from published tables.
"""

import base64
import json
import pathlib
import sys

import numpy as np
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

ROOT = pathlib.Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "ml"))
from farwall import geometry, reading  # noqa: E402

FRAME = (12, 9)
PICTURES = (("a whole number of times smaller", 48, 36), ("exactly half the size", 24, 18), ("half as wide, just as tall", 24, 9),
            ("a broken number of times smaller", 41, 29), ("taller than wide", 20, 47), ("exactly the frame", 12, 9),
            ("smaller than the frame", 7, 5), ("wide enough but not tall enough", 40, 6), ("one spot wide", 1, 30))


def photo_with_note(path):
    ramp = np.linspace(60, 200, 64, dtype=np.uint8)
    picture = Image.fromarray(np.repeat(np.tile(ramp, (48, 1))[..., None], 3, -1))
    exif = Image.Exif()
    exif[0x010F], exif[0x0110], exif[0x0131] = "Made up", "Example Phone 1", "Example 1.0"
    inside = exif.get_ifd(0x8769)
    inside[0x920A], inside[0xA405] = IFDRational(222, 100), 13
    inside[0xA002], inside[0xA003] = 64, 48
    picture.save(path, quality=85, exif=exif)


def squeezed_pictures(path):
    rng, cases = np.random.default_rng(5), []
    for name, width, height in PICTURES:
        y, x = np.mgrid[0:height, 0:width]
        waves = np.stack([127 + 100 * np.sin(x / width * 9 + c) * np.cos(y / height * 7 - c) for c in range(3)], -1)
        photo = np.clip(waves + rng.normal(0, 20, waves.shape), 0, 255).astype(np.uint8)
        solid = np.full((height, width), 255, np.uint8)
        cases.append(dict(name=name, width=width, height=height,
                          rgba=base64.b64encode(np.dstack([photo, solid]).tobytes()).decode(),
                          rgb_squeezed=base64.b64encode(geometry.squeeze(photo, FRAME).tobytes()).decode()))
    about = "Small made-up pictures and the squeezed result from OpenCV, as base64 bytes. The browser code must give the very same bytes."
    path.write_text(json.dumps(dict(about=about, frame=FRAME, cases=cases), indent=1), encoding="utf8", newline="\n")


def two_looks(path):
    """Made-up model answers, and what the reading must make of them."""
    rng, cases = np.random.default_rng(11), []
    for width, height, guess in ((4032, 3024, 1.31), (3024, 4032, 0.8), (1920, 1080, 1.5), (601, 733, 2.05), (300, 300, 0.52)):
        parts = reading.natural_parts(guess)
        def rows(count, shape):
            made = np.column_stack([rng.normal(0, 0.3, count), rng.normal(np.log(shape), 0.1, count), rng.normal(0, 0.2, (count, 2)),
                                    rng.normal(1, 2, count), rng.uniform(0.04, 0.3, (count, 2))])
            return made.round(5).tolist()
        first, second = rows(2, guess), rows(len(parts), reading.NATURAL)
        cases.append(dict(width=width, height=height, guess=guess, pixels=[reading.pixels(p, width, height) for p in parts],
                          first=first, second=second, answer=vars(reading.combine(first, second, parts))))
    about = ("`guess` is the true shape from the first look. `pixels` are the parts for the second, as x, y, width, height. "
             "`copies` are the sizes that large photos are brought down to first.")
    sizes = ((4032, 3024), (3024, 4032), (1025, 683), (1024, 576), (640, 480), (9000, 11), (12288, 9217))
    copies = [dict(size=size, copy=reading.copy_size(*size)) for size in sizes]
    path.write_text(json.dumps(dict(about=about, copies=copies, cases=cases), indent=1), encoding="utf8", newline="\n")


if __name__ == "__main__":
    photo_with_note(ROOT / "contract" / "photo-with-note.jpg")
    squeezed_pictures(ROOT / "contract" / "squeeze-cases.json")
    two_looks(ROOT / "contract" / "look-cases.json")

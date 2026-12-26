"""Let the exported model read the example photos of the site, and write down what it says.

The landing page takes its numbers from this file, and `web/checks/page.mjs` compares them with what the
browser reads.

    python scripts/read_pictures.py    # after every export
"""

from __future__ import annotations

import dataclasses
import json
import math
import pathlib
import sys

import cv2

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import reading, served  # noqa: E402

READINGS = served.CONTRACT / "readings.json"
EXAMPLES = served.CONTRACT.parent / "web" / "public" / "examples"
NAMES = ("loft", "table", "kitchen")


def said(ask, photo, about: dict) -> dict:
    """The model's answer in the page's own terms, and the shape its first look saw, which places the parts."""
    looks, = reading.look_twice(ask, [photo])
    height, width = photo.shape[:2]
    answer = reading.settle(reading.combine(looks.first, looks.second, looks.parts), width / height, about)

    def short(ranged):
        return [round(value, 4) for value in dataclasses.astuple(ranged)]
    return dict(lens=short(answer.lens), true_shape=short(answer.true_shape), file_shape=round(width / height, 4),
                stretch=short(answer.stretch), verdict=answer.verdict, is_room=answer.is_room,
                first_shape=round(math.exp(reading.average(looks.first[:, 1], looks.first[:, 6])[0]), 4))


def readings() -> dict:
    ask = served.open_model(served.CONTRACT / "farwall.onnx")
    about = json.loads((served.CONTRACT / "model.json").read_text("utf8"))
    return dict(model=about["sha256"], examples={name: said(ask, cv2.imread(str(EXAMPLES / f"{name}.webp")), about) for name in NAMES})


if __name__ == "__main__":
    told = readings()
    READINGS.write_text(json.dumps(told, indent=1) + "\n", "utf8", newline="\n")
    for name, it in told["examples"].items():
        print(f"{name:8} lens {it['lens'][0]:5.1f} ({it['lens'][1]:.1f} to {it['lens'][2]:.1f})  stretch {it['stretch'][0]:.2f} "
              f"({it['stretch'][1]:.2f} to {it['stretch'][2]:.2f})  {it['verdict']}{'' if it['is_room'] else ', not a room'}")

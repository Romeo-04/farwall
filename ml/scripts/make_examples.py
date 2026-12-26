"""Make the checker's three example photos, whose lens and stretch are known exactly.

Each is a picture taken inside a 360 degree photo of a room the model never trained on. The rooms and
the framing were picked by looks, before the model had read any of them, and stay as they are
whatever it answers.

    python scripts/make_examples.py --rooms data/rooms --out ../web/public/examples --list ../web/src/check/examples.json

--rooms holds the "tonemapped" JPG and the info JSON of each room from polyhaven.com (CC0).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import geometry  # noqa: E402

LONG_SIDE, SMALL_SIDE = 1280, 560

# The lens in mm, the shape the camera took, and how much wider the file was made afterwards.
PICKS = [
    dict(id="loft", room="brown_photostudio_02", lens=13, shape=4 / 3, stretch=1.0, yaw=316, pitch=-7),
    dict(id="table", room="christmas_photo_studio_07", lens=26, shape=3 / 4, stretch=1.0, yaw=256, pitch=-9),
    dict(id="kitchen", room="studio_country_hall", lens=26, shape=4 / 3, stretch=1.2, yaw=20, pitch=-7),
]


def tone(picture: np.ndarray) -> np.ndarray:
    """A little contrast and colour: these files are toned flat, a phone's photos are not."""
    light = picture.astype(np.float32) / 255
    light = light + 0.35 * (light * light * (3 - 2 * light) - light)
    grey = light.mean(axis=2, keepdims=True)
    return np.clip((grey + (light - grey) * 1.12) * 255 + 0.5, 0, 255).astype(np.uint8)


def take(panorama: np.ndarray, pick: dict) -> np.ndarray:
    view = geometry.View.from_lens(pick["lens"], pick["shape"])
    file_shape = pick["shape"] * pick["stretch"]
    width = LONG_SIDE if file_shape >= 1 else round(LONG_SIDE * file_shape)
    height = round(width / file_shape)
    # Taken at twice the size and made smaller, so thin lines stay clean.
    large = geometry.look(panorama, view, pick["yaw"], pick["pitch"], size=(width * 2, height * 2))
    return tone(cv2.resize(large, (width, height), interpolation=cv2.INTER_AREA))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rooms", type=pathlib.Path, required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True, help="folder for the pictures")
    parser.add_argument("--list", type=pathlib.Path, required=True, help="file for what is known about them")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    told = []
    for pick in PICKS:
        photo = take(cv2.imread(str(args.rooms / f"{pick['room']}.jpg")), pick)
        height, width = photo.shape[:2]
        shrink = SMALL_SIDE / max(width, height)
        small = cv2.resize(photo, (round(width * shrink), round(height * shrink)), interpolation=cv2.INTER_AREA)
        for name, picture, quality in ((pick["id"], photo, 86), (f"{pick['id']}-small", small, 82)):
            cv2.imwrite(str(args.out / f"{name}.webp"), picture, [cv2.IMWRITE_WEBP_QUALITY, quality])
        about = json.loads((args.rooms / f"{pick['room']}.json").read_text("utf8"))
        told.append(dict(
            id=pick["id"], width=width, height=height, lens=pick["lens"], stretch=pick["stretch"],
            room=about["name"], author=", ".join(about["authors"]), licence="CC0",
            source=f"https://polyhaven.com/a/{pick['room']}"))
        print(pick["id"], f"{width}x{height}", f"{(args.out / (pick['id'] + '.webp')).stat().st_size / 1000:.0f} kB")
    args.list.write_text(json.dumps(told, indent=2) + "\n", "utf8", newline="\n")


if __name__ == "__main__":
    main()

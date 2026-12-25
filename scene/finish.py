"""Turn baked light into the pictures the site loads. Needs numpy, OpenCV and Pillow.

    python scene/finish.py BAKE_DIR web/public/set

Writes NAME.webp and a half-size NAME-s.webp for phones, and wall.webp: the far wall alone, for the
photo checker. Rerun it to change colours: no new bake needed.
"""

import pathlib
import sys

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import grade  # noqa: E402

INSIDE, OUTSIDE = ("far", "walls", "bed", "things"), ("set",)
QUALITY = {"far": 96, "walls": 92}  # Large plain walls show the blocks of a small file first.
FOLDED = ("bed", "things")  # Cloth that lies inside the bed frame gets no light and would peep out as black marks.
BURIED = 0.02
WALL = 0.54  # The headboard hides the rest of the far wall, so no light was worked out there.
WALL_SHAPE = 2.9 / 2.5  # Width and height in room.py. The bake is square, whatever the shape of the wall.
WALL_WIDTH = 1600


def main(source: pathlib.Path, target: pathlib.Path):
    target.mkdir(parents=True, exist_ok=True)
    ground = float((source / "ground-level.txt").read_text())
    for name in INSIDE + OUTSIDE:
        lit, paint, glow = (np.load(source / f"{name}.{part}.npy").astype(np.float32) for part in ("light", "paint", "glow"))
        # The room's own light is set in light.py. Outside, open ground must match the page colour.
        exposure = 1.0 if name in INSIDE else 1.0 / ground
        used = (paint.sum(-1) + glow.sum(-1)) > 1e-4
        if name in FOLDED:
            buried = used & (lit.mean(-1) < BURIED) & (glow.sum(-1) < 1e-3)
            used &= ~cv2.dilate(buried.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        picture = grade.screen(lit * paint * exposure + glow * 0.9)
        save(target / name, fill(picture, used), QUALITY.get(name, 84))
        if name == "far":
            save_wall(target / "wall.webp", picture)
        print(f"{name}: exposure {exposure:.2f}, average colour {(picture[used].mean(0) * 255).round().astype(int)}")
    for name in ("room", "gear"):
        kept = np.load(source / f"shadow-{name}.light.npy").astype(np.float32).mean(-1)
        dark = np.clip(1 - kept / np.median(kept[:8]), 0, 1) * edge_fade(len(kept))
        Image.fromarray((dark * 255).round().astype(np.uint8)).save(target / f"shadow-{name}.webp", quality=88, method=6)
        print(f"shadow-{name}: darkest {dark.max():.2f}")


def save_wall(path, picture):
    """The free upper part of the far wall. Made larger here, where shades are not yet in whole steps."""
    free = picture[: round(len(picture) * WALL)]
    large = cv2.resize(free, (WALL_WIDTH, round(WALL_WIDTH * WALL / WALL_SHAPE)), interpolation=cv2.INTER_CUBIC)
    grain = np.random.default_rng(2).normal(0, 0.6, (*large.shape[:2], 1)).astype(np.float32)
    shades = (large.clip(0, 1) * 255 + grain).clip(0, 255).round().astype(np.uint8)
    Image.fromarray(shades).save(path, quality=92, method=6)


def edge_fade(size, rim=0.12):
    """The shadow picture ends in nothing, so no square edge shows on the page."""
    ramp = np.clip(np.minimum(np.arange(size), np.arange(size)[::-1]) / (size * rim), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    return np.outer(ramp, ramp)


def fill(picture, used):
    """Spread colour into the unused gaps, so they never show as dark lines when seen from afar."""
    if used.all():
        return picture
    levels, weight, colour = [], used.astype(np.float32), picture.astype(np.float32) * used[..., None]
    while min(weight.shape) > 2:
        levels.append((colour, weight))
        size = (weight.shape[1] // 2, weight.shape[0] // 2)
        colour, weight = (cv2.resize(x, size, interpolation=cv2.INTER_AREA) for x in (colour, weight))
    colour = colour / np.maximum(weight, 1e-6)[..., None]
    for finer, amount in reversed(levels):
        colour = cv2.resize(colour, amount.shape[::-1], interpolation=cv2.INTER_LINEAR)
        some = amount[..., None] > 1e-3
        colour = np.where(some, finer / np.maximum(amount, 1e-3)[..., None], colour)
    return np.where(used[..., None], picture, colour)


def save(path, picture, quality):
    """A trace of grain hides the steps between neighbouring shades."""
    height, width = picture.shape[:2]
    grain = np.random.default_rng(1).normal(0, 0.5 if quality > 90 else 0, (height, width, 1)).astype(np.float32)
    for suffix, scale in (("", 1), ("-s", 2)):
        sized = cv2.resize(picture, (width // scale, height // scale), interpolation=cv2.INTER_AREA) if scale > 1 else picture
        shades = sized.clip(0, 1) * 255 + grain[: height // scale, : width // scale]
        Image.fromarray(shades.clip(0, 255).round().astype(np.uint8)).save(f"{path}{suffix}.webp", quality=quality, method=6)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))

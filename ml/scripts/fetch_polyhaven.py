"""Download 360 degree photos of furnished rooms from Poly Haven (CC0).

Their files hold more light than a screen can show. This keeps a 1,024 px copy, with the light brought
down the way a camera does it. Resumes where it stopped.

    python scripts/fetch_polyhaven.py data/polyhaven
"""

import argparse
import json
import pathlib
import time
import urllib.request

import cv2
import numpy as np

LIST = "https://api.polyhaven.com/assets?type=hdris&categories=indoor"
FILE = "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/{}_1k.hdr"
AGENT = {"User-Agent": "research-client/1.0"}

FURNISHED = {
    "couch", "bed", "table", "chair", "room", "carpet", "curtain", "kitchen", "door", "window", "wooden floor", "tile",
    "tiles", "victorian", "museum", "hall", "bench", "seat", "lamp", "desk", "sofa", "bathroom", "office", "hotel",
    "living room", "bedroom", "wood", "church", "arch", "empty", "white",
}
NO_ROOM = {
    "tunnel", "cave", "infinity", "softbox", "umbrella", "backdrop", "sewer", "mine", "greenhouse", "parking", "garage",
    "warehouse",
}


def rooms(listed: dict) -> list[str]:
    """The most furnished first. Photo studios are full of lamps on stands, so they stay out."""
    fits = {name: len(FURNISHED & set(item["tags"])) for name, item in listed.items()
            if "studio" not in item["categories"] and not NO_ROOM & set(item["tags"])}
    return [name for name, count in sorted(fits.items(), key=lambda kv: (kv[1], kv[0]), reverse=True) if count]


def as_photo(light: np.ndarray) -> np.ndarray:
    """Bring the light down as a camera would: the middle of the room becomes a middle grey, lamps turn white softly."""
    light = np.nan_to_num(light.astype(np.float32), posinf=1e4)
    light *= 0.18 / max(1e-6, float(np.exp(np.log(light.mean(-1) + 1e-4).mean()))) * 1.3
    light = light * (1 + light / 16) / (1 + light)
    return (np.clip(light, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)


def fetch(address: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(address, headers=AGENT), timeout=60) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--most", type=int, default=1000, help="stop after this many, to try it out")
    args = parser.parse_args()
    folder = args.out / "img"
    folder.mkdir(parents=True, exist_ok=True)
    chosen = rooms(json.loads(fetch(LIST)))[:args.most]
    for name in chosen:
        target = folder / f"{name}.jpg"
        if not target.exists():
            light = cv2.imdecode(np.frombuffer(fetch(FILE.format(name)), np.uint8), cv2.IMREAD_ANYDEPTH | cv2.IMREAD_COLOR)
            target.write_bytes(cv2.imencode(".jpg", as_photo(light), [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tobytes())
            time.sleep(0.3)
    print("DONE", len(chosen), "rooms")


if __name__ == "__main__":
    main()

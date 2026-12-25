"""Ask the best free tools about the very files that Farwall is tested on.

    python scripts/rivals.py data litecalib --source DIR --weights DIR --libs DIR
    python scripts/rivals.py data geocalib --source DIR --weights FILE --libs DIR

Each tool has needs of its own, so this runs in the tool's Python: only NumPy, OpenCV and what the tool
wants must be there. `--source` is the folder that holds the tool's package, `--libs` any extra packages.
The answers go to `results/answers/`, next to Farwall's, and `scripts/evaluate.py data score` reads them all.

- LiteCalib (2026, Apache-2.0): https://arxiv.org/abs/2611.36291. Its small model.
- GeoCalib (2024, Apache-2.0, weights CC BY 4.0): https://github.com/cvg/GeoCalib. It takes square pixels for
  granted, so there is nothing to ask it about a stretch.
"""

import argparse
import json
import math
import os
import pathlib
import site
import sys
import time

FILM_DIAGONAL_MM = 43.267


def litecalib(weights, threads):
    import torch
    from PIL import Image
    import litecalib as tool
    torch.set_num_threads(threads)
    model = tool.load(str(weights), device="cpu")

    def lens(photo):
        seen = model.calibrate(Image.fromarray(photo[..., ::-1]), "pinhole").K[0]
        return math.sqrt(float(seen[0, 0]) * float(seen[1, 1])) * FILM_DIAGONAL_MM / math.hypot(*photo.shape[:2])

    def stretch(photo):
        """Its own setting for pixels that may not be square. More pixels per degree across means stretched."""
        seen = model.fit(model.predict_rays(Image.fromarray(photo[..., ::-1])), "pinhole", square_pixels=False).K[0]
        return float(seen[0, 0]) / float(seen[1, 1])
    return "LiteCalib small", lens, stretch


def geocalib(weights, threads):
    import numpy as np
    import torch
    from geocalib import GeoCalib
    torch.set_num_threads(threads)
    model = GeoCalib(weights=str(weights))

    def lens(photo):
        picture = torch.from_numpy(np.ascontiguousarray(photo[..., ::-1])).permute(2, 0, 1).float() / 255
        with torch.no_grad():
            return float(model.calibrate(picture)["camera"].f[0, 1]) * FILM_DIAGONAL_MM / math.hypot(*photo.shape[:2])
    return "GeoCalib", lens, None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    parser.add_argument("tool", choices=("litecalib", "geocalib"))
    parser.add_argument("--source", type=pathlib.Path, required=True)
    parser.add_argument("--weights", type=pathlib.Path, required=True)
    parser.add_argument("--libs", type=pathlib.Path, nargs="*", default=[])
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--practice", action="store_true", help="use the validation photos")
    parser.add_argument("--most", type=int, help="stop each list after this many photos, to try the script")
    args = parser.parse_args()
    sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[1]), str(args.source)]
    sys.path += [site.getusersitepackages(), *map(str, args.libs)]
    os.environ["HF_HUB_OFFLINE"] = "1"
    from farwall import exam

    photos, folder = exam.final_test(args.data, args.practice)
    name, lens, stretch = globals()[args.tool](args.weights, args.threads)
    files = [args.weights] if args.weights.is_file() else [f for f in args.weights.rglob("*") if f.is_file()]
    out = dict(tool=name, bytes=sum(f.stat().st_size for f in files), lens=[], stretch={})
    began = time.time()
    for row in photos["lens"][:args.most]:
        out["lens"].append(dict(id=row["id"], lens=lens(exam.photo_of(args.data, row))))
    out["seconds_each"] = round((time.time() - began) / len(out["lens"]), 2)
    print(name, "read", len(out["lens"]), "lenses,", out["seconds_each"], "s each", flush=True)
    for wanted in exam.STRETCHES if stretch else ():
        rows = (photos["stretch"] + photos["lens"])[:args.most]
        out["stretch"][str(wanted)] = [dict(id=r["id"], stretch=stretch(exam.stretched(exam.photo_of(args.data, r), exam.number_of(r), wanted)))
                                       for r in rows]
        print(name, "read", len(rows), "files, stretch", wanted, f"{(time.time() - began) / 60:.1f} min", flush=True)
    (folder / "answers").mkdir(parents=True, exist_ok=True)
    (folder / "answers" / f"{args.tool}.json").write_text(json.dumps(out) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()

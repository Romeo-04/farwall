"""The same exam for every network that was tried, for the log in docs/evaluation.md.

    python scripts/grade_runs.py data        writes ml/results/tries.json

The exam was made stricter while the network was being made, so the marks in the old training logs cannot be
compared with each other. Here every network reads today's validation photos again. No test photo is touched.
The first two runs are left out: they were free to practise on photos that are validation photos today.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

import torch

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import exam, sources  # noqa: E402
from farwall.model import OUTPUTS, Reader  # noqa: E402
from farwall.teacher import Teacher  # noqa: E402
from farwall.train import answers, open_kept  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
SHAPE = [OUTPUTS.index("shape"), OUTPUTS.index("shape_spread")]
TRIES = (  # The file in ml/runs, its kind, whether it reads whole photos too, and what was new.
    ("03/best.pt", Reader, True, "The small network after 3,200 steps"),
    ("06/best.pt", Reader, True, "The same after 17,200 steps"),
    ("07/best.pt", Reader, True, "A larger network, 6,000 steps, with practice pictures whose pixels give nothing away"),
    ("08/best.pt", Reader, True, "The small network again, 4,000 more steps with those practice pictures"),
    ("lab1/last.pt", Reader, False, "The small network, 10,000 more steps on the second look only"),
    ("teacher/best.pt", Teacher, False, "The teacher, 16,000 steps on the second look only"),
    ("09/best.pt", Reader, True, "The small network after 19,500 more steps, taught by the teacher"),
)


def run_of(file: str) -> str:
    return file.partition("/")[0]


def grade(ask, photos, whole: bool) -> dict:
    """The marks for the second look, which every network can take, and those for whole photos."""
    def shapes(pictures):
        rows = ask(pictures)
        return rows if rows.shape[1] == len(SHAPE) else rows[:, SHAPE]
    marks = dict(second_look=photos.grade_parts(shapes)["stretch_rank"])
    if whole:
        found = photos.grade(ask)
        marks |= {name: found[name] for name in ("lens_miss", "few_each_miss", "even_miss", "stretch_rank")}
    return marks


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    photos = exam.Validation(args.data, sources.gather(args.data))
    tries = []
    for file, kind, whole, new in TRIES:
        model, _ = open_kept(kind, ROOT / "ml/runs" / file)
        numbers = sum(p.numel() for p in model.parameters())
        tries.append(dict(run=run_of(file), new=new, numbers=numbers, **grade(answers(model.to(device).eval(), device), photos, whole)))
        print(json.dumps(tries[-1]), flush=True)
    used = json.loads((ROOT / "contract/model.json").read_text(encoding="utf8"))["made_from"]["run"]
    found = dict(lens_photos=len(photos.rows), stretch_photos=len(photos.pairs), used=used, tries=tries)
    (exam.RESULTS / "tries.json").write_text(json.dumps(found, indent=1) + "\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()

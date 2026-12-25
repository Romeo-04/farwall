"""The hand check of the final test photos: which of them show a room?

    python scripts/hand_check.py data sheets
    python scripts/hand_check.py data keep --not-rooms data/handcheck/not-rooms.txt

The first call lays out all candidates in random order, each with a number and nothing else: no lens,
no title, no name. Whoever looks at the sheets writes down the numbers that are not rooms. The second call
turns them into `results/test-photos.json`, the list that every tool is tested on. Do this before the first
result exists.
"""

import argparse
import json
import pathlib
import re
import sys

import cv2
import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import exam, sources  # noqa: E402

RULE = (
    "The inside of a room in a home, hotel, office, school, hospital or restaurant, old or new, with at least two of "
    "floor, wall, ceiling and furniture in view. Left out: pictures more than half filled by one thing or person; "
    "lobbies, lounges and other halls, churches, stairways and corridors; museum displays, shops, casinos and vehicles; "
    "adverts, collages, scans of old prints and pictures made by a computer; fisheye pictures and framed pictures."
)
MOST_EACH = 3  # Photos per person, so nobody's style decides a score.
ACROSS, DOWN, CELL = 8, 6, (250, 188)


def candidates(root):
    """Every candidate once, always in the same random order."""
    lists = sources.gather(root)
    rows = [("lens", r) for r in lists["test"]] + [("stretch", r) for r in lists["plain_test"]]
    return [rows[i] for i in np.random.default_rng(20261226).permutation(len(rows))]


def sheets(root):
    folder, rows, each = root / "handcheck", candidates(root), ACROSS * DOWN
    folder.mkdir(exist_ok=True)
    for start in range(0, len(rows), each):
        sheet = np.full((DOWN * CELL[1], ACROSS * CELL[0], 3), 40, np.uint8)
        for i, (_, row) in enumerate(rows[start:start + each]):
            photo = exam.photo_of(root, row)
            share = min((CELL[0] - 6) / photo.shape[1], (CELL[1] - 6) / photo.shape[0])
            photo = cv2.resize(photo, None, fx=share, fy=share, interpolation=cv2.INTER_AREA)
            x, y = i % ACROSS * CELL[0] + 3, i // ACROSS * CELL[1] + 3
            sheet[y:y + photo.shape[0], x:x + photo.shape[1]] = photo
            cv2.rectangle(sheet, (x, y), (x + 46, y + 24), (0, 0, 0), -1)
            cv2.putText(sheet, str(start + i), (x + 4, y + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.imwrite(str(folder / f"sheet-{start // each:02d}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(f"{len(rows)} photos on {-(-len(rows) // each)} sheets in {folder}")


def page_of(test, row):
    """The photo's own page, by number: the usual address often spells out a name."""
    if test == "lens":
        return f"https://commons.wikimedia.org/?curid={row['id']}"
    return "https://www.flickr.com/photo.gne?id=" + re.search(r"/photos/[^/]+/(\d+)", row["page"])[1]


def keep(root, not_rooms):
    out = {int(n) for n in not_rooms.read_text().split()}
    credits = {c["id"]: c for c in map(json.loads, (root / "commons" / "credits.jsonl").open(encoding="utf8"))}
    kept, taken = dict(lens=[], stretch=[]), {}
    for number, (test, row) in enumerate(candidates(root)):
        # Both lists come from people who are in no other list. The order is random, so the first three are too.
        person = row.get("grp") or sources.person_of(row["author"])
        if number in out or taken.get(person, 0) >= MOST_EACH:
            continue
        taken[person] = taken.get(person, 0) + 1
        license = (credits[row["id"]] if test == "lens" else row)["license"]
        kept[test].append(dict(id=row["id"], page=page_of(test, row), license=license))
    found = dict(rule=RULE, most_each=MOST_EACH, checked=len(candidates(root)), not_rooms=len(out),
                 people={t: len({r.get("grp") or sources.person_of(r["author"]) for k, r in candidates(root)
                                 if k == t and r["id"] in {p["id"] for p in kept[t]}}) for t in kept}, **kept)
    target = pathlib.Path(__file__).parents[1] / "results" / "test-photos.json"
    target.write_text(json.dumps(found, indent=1) + "\n", encoding="utf8", newline="\n")
    print({k: len(v) if isinstance(v, list) else v for k, v in found.items() if k != "rule"})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    parser.add_argument("step", choices=("sheets", "keep"))
    parser.add_argument("--not-rooms", type=pathlib.Path, help="a text file with the numbers that are no rooms")
    args = parser.parse_args()
    sheets(args.data) if args.step == "sheets" else keep(args.data, args.not_rooms)


if __name__ == "__main__":
    main()

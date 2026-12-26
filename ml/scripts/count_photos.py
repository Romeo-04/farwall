"""Count the photos behind Farwall: how many, by how many people, through which lenses, under which licences.

    python scripts/count_photos.py data

Writes `results/photos.json`. The data card takes its numbers from there. No names, only counts.
"""

import argparse
import collections
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import data, metrics, sources  # noqa: E402

OPEN_IMAGES = "https://creativecommons.org/licenses/by/2.0/"  # How that list writes its one licence.
RESULTS = pathlib.Path(__file__).parents[1] / "results"


def count_one(rows):
    noted = [r.get("license") or "not noted" for r in rows]
    licences = collections.Counter("CC BY 2.0" if n == OPEN_IMAGES else n for n in noted)
    people = collections.Counter(sources.person(r) for r in rows)
    found = dict(photos=len(rows), people=len(people), most_by_one=max(people.values(), default=0), licences=dict(licences.most_common()))
    lenses = [r["f35"] for r in rows if r.get("f35")]
    if lenses:
        kinds = np.bincount(np.searchsorted(list(metrics.KINDS.values()), lenses), minlength=len(metrics.KINDS))
        found |= dict(shortest_mm=min(lenses), longest_mm=max(lenses), kinds=dict(zip(metrics.KINDS, kinds.tolist())))
    return found


def count_rounds(files, panoramas):
    """The 360° photos. Those from Poly Haven carry no author here: the site puts them all under CC0."""
    rows = [panoramas.get(f.stem, dict(author="Poly Haven", license="CC0")) for f in files]
    return count_one([{k: r[k] for k in ("author", "license") if k in r} for r in rows]) | {
        "from": dict(collections.Counter(f.parent.parent.name for f in files))}


def count(root, kept=None):
    lists = sources.gather(root)
    credits = {r["id"]: r["license"] for r in data.read_rows(root / "commons" / "credits.jsonl")}
    panoramas = {r["id"]: r for r in data.read_rows(root / "panoramas" / "rows.jsonl")}
    found = {}
    for name, rows in lists.items():
        if name.startswith("rounds"):
            found[name] = count_rounds(rows, panoramas)
        else:
            found[name] = count_one([r | dict(license=r.get("license") or credits.get(r["id"])) for r in rows])
    for test, candidates in (("lens", "test"), ("stretch", "plain_test")):
        licence = {p["id"]: p["license"] for p in (kept or {}).get(test, [])}
        found[f"{test}_test"] = count_one([r | dict(license=licence[r["id"]]) for r in lists[candidates] if r["id"] in licence])
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    found = count(parser.parse_args().data, json.loads((RESULTS / "test-photos.json").read_text(encoding="utf8")))
    (RESULTS / "photos.json").write_text(json.dumps(found, indent=1, ensure_ascii=False) + "\n", encoding="utf8", newline="\n")
    for name, one in found.items():
        print(name, one)


if __name__ == "__main__":
    main()

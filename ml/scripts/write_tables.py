"""Writes the results into the documents, so that no number in them is typed by hand.

    python scripts/write_tables.py          after `grade_runs.py data` and `evaluate.py data score`

A document marks the place with two lines: `<!-- table: lens -->` and `<!-- end -->`.
"""

from __future__ import annotations

import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
RESULTS = ROOT / "ml/results/test.json", ROOT / "ml/results/tries.json"
DOCUMENTS = ("README.md", "docs/evaluation.md", "docs/model-card.md")
PLACE = re.compile(r"(<!-- table: (.*?) -->\n)(.*?)(<!-- end -->)", re.DOTALL)


def percent(value): return f"{100 * value:.1f}%"
def rank(value): return f"{value:.3f}"
def megabytes(value): return f"{value / 1e6:.1f} MB"
def ranged(values, say): return f"{say(values[0])} ({say(values[1])} to {say(values[2])})"


def table(head, rows) -> str:
    return "".join(f"| {' | '.join(line)} |\n" for line in (head, ["---"] * len(head), *rows))


def called(results, tool):
    return {"farwall": "**Farwall**", "always": "Always saying 26 mm"}.get(tool) or results["names"][tool]


def targets(results) -> str:
    ours, size = results["lens"]["farwall"], results["bytes"]["farwall"]
    stretched = results["stretch"]["all"]["farwall"]["1.2"]["rank"]
    checks = [
        ("M1", "Typical miss of the lens", "10% or less", ranged(ours["miss"], percent), ours["miss"][0] <= 0.10),
        ("M1b", "The same, averaged over four kinds of lens", "12% or less", ranged(ours["even_miss"], percent), ours["even_miss"][0] <= 0.12),
        ("M2", "Very wide photos ranked above the rest", "0.95 or more", ranged(ours["wide_rank"], rank), ours["wide_rank"][0] >= 0.95),
        ("M3", "Photos widened by 20% ranked above untouched ones", "0.85 or more", ranged(stretched, rank), stretched[0] >= 0.85),
        ("M4", "The stated 80% range holds the true lens", "72% to 88%", ranged(ours["in_range"], percent), 0.72 <= ours["in_range"][0] <= 0.88),
        ("M5", "Size of the model file", "10 MB or less", megabytes(size), size <= 10e6),
    ]
    return table(["#", "Check", "Target", "Result", ""], [[*check, "met" if met else "**missed**"] for *check, met in checks])


def photos(results) -> str:
    counts = results["counts"]
    return table(["Test", "Photos", "People who took them"], [
        ["Lens: rooms whose camera wrote down its lens", str(counts["lens_photos"]), str(counts["lens_people"])],
        ["Stretch: these rooms and others, each in four versions", str(counts["stretch_photos"]), str(counts["stretch_people"])],
        ["Pictures that show no room", str(counts["no_rooms"]), str(counts["no_rooms_people"])]])


def lens(results) -> str:
    wide = results["counts"]["very_wide"]
    return table(["", "Typical miss", "Averaged over four kinds of lens", "Less than 25% off", "Very wide ranked first", "Very wide found",
                  "Wrongly called very wide", "Model"], [
        [called(results, tool), ranged(s["miss"], percent), ranged(s["even_miss"], percent), percent(s["within_25"]), ranged(s["wide_rank"], rank),
         f"{s['wide_found']} of {wide}", str(s["wide_wrongly"]), megabytes(results["bytes"][tool]) if tool in results["bytes"] else "none"]
        for tool, s in results["lens"].items()])


def kinds(results) -> str:
    first = results["lens"]["farwall"]["by_kind"]
    return table(["Typical miss", *(f"{kind[0].upper()}{kind[1:]} ({count} photos)" for kind, (_, count) in first.items())],
                 [[called(results, tool), *(percent(miss) for miss, _ in s["by_kind"].values())] for tool, s in results["lens"].items()])


def stretch(results) -> str:
    steps, found = ("1.1", "1.2", "1.3"), results["stretch"]["all"]
    return table(["", "10% wider", "20% wider", "30% wider", "What it read from a photo made 20% wider"], [
        [called(results, tool), *((ranged(found[tool][s]["rank"], rank) for s in steps) if tool in found else ["cannot tell"] * 3),
         f"{found[tool]['1.2']['typical']:.2f}" if tool in found else "nothing"] for tool in results["names"]])


def verdict(results) -> str:
    said = results["verdicts"]
    return table(["The photo was made wider by", "Called wider", "Called narrower"], [
        ["nothing" if s == "1.0" else f"{100 * float(s) - 100:.0f}%", ranged(share, percent), percent(said["called_narrower"][s])]
        for s, share in said["called_wider"].items()])


def ways(results) -> str:
    whole = dict(miss=results["lens"]["farwall"]["miss"][0], stretch_rank=results["stretch"]["all"]["farwall"]["1.2"]["rank"][0])
    return table(["", "Typical miss of the lens", "Photos widened by 20% ranked above untouched ones"], [
        [name, percent(way["miss"]), rank(way["stretch_rank"])] for name, way in
        (("One look at the whole photo", results["ways"]["once"]), ("and its mirror image", results["ways"]["mirrored"]),
         ("and seven parts of it, as Farwall does", whole))])


def doubt(results) -> str:
    said, counts = results["doubt"], results["counts"]
    return table(["", "Called \"no room\""], [
        [f"{counts['no_rooms']} pictures of other things", percent(said["no_rooms_known"])],
        [f"{counts['lens_photos']} rooms", percent(said["rooms_refused"])]])


def tries(results) -> str:
    log = results["tries"]
    def line(one):
        used = one["run"] == log["used"]
        return [f"**{one['new']} (in use)**" if used else one["new"], f"{one['numbers'] / 1e6:.1f} M",
                *(say(one[name]) if name in one else "not asked" for name, say in (("lens_miss", percent), ("few_each_miss", percent), ("even_miss", percent), ("stretch_rank", rank))),
                rank(one["second_look"])]
    return table(["What was tried", "Numbers in the network", "Typical miss of the lens", "At most three photos of each photographer",
                  "Averaged over four kinds of lens", "Widened by 20%, both looks", "Widened by 20%, second look alone"], [line(one) for one in log["tries"]])


TABLES = dict(targets=targets, photos=photos, lens=lens, kinds=kinds, stretch=stretch, verdict=verdict, ways=ways, doubt=doubt, tries=tries)


def read_results() -> dict:
    test, log = (json.loads(file.read_text(encoding="utf8")) for file in RESULTS)
    return test | dict(tries=log)


def fill(text: str, results: dict) -> str:
    new, found = PLACE.subn(lambda place: f"{place[1]}\n{TABLES[place[2]](results)}\n{place[4]}", text)
    if found != text.count("<!-- table: "):
        raise ValueError("a table has no end mark")
    return new


if __name__ == "__main__":
    found = read_results()
    for name in DOCUMENTS:
        document = ROOT / name
        document.write_text(fill(document.read_text(encoding="utf8"), found), encoding="utf8", newline="\n")
        print(f"wrote the tables in {name}")

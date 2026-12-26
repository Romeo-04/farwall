"""The final test. Every result in the docs and on the page comes from the files this writes.

    python scripts/evaluate.py data ask          Farwall reads every test file: results/answers/farwall.json
    python scripts/evaluate.py data score        all scores: results/test.json and results/page.json
    python scripts/write_tables.py               the same numbers, as tables in the documents

`scripts/rivals.py` asks the free tools about the same files after the first step. With `--practice` everything uses
the validation photos and lands in `runs/practice/`: that is for trying the scripts, and for nothing else.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import exam, metrics, reading, served, sources  # noqa: E402

VERY_WIDE = 20  # In mm. A phone's 0.5x camera is 13, its main camera 23 to 28.
ALWAYS = 26.0  # What a tool would say that never looks at the photo.
DRAWS = 2000  # How often the photographers are drawn anew to see how much a score depends on them.
# Looking once, looking also at the mirror image, and the whole method. Each is a pair of lens and log shape.
WAYS = dict(once=lambda one: (one.first[0, 0], one.first[0, 1]),
            mirrored=lambda one: tuple(reading.average(one.first[:, c], one.first[:, c + 5])[0] for c in (0, 1)))


# --- asking ---------------------------------------------------------------------------------------

def ask_farwall(root, photos, lists, about) -> dict:
    ask, centre = served.open_model(served.CONTRACT / about["file"]), math.log(about["lens_centre_mm"])
    # The simpler ways lean too. Each gets its own lean, from the validation photos as always.
    shapes, looks = exam.read_stretched(ask, root, lists["plain_val"], 1.0)
    leans = {name: metrics.lean(np.log(shapes), [way(one)[1] for one in looks]) for name, way in WAYS.items()}

    def lens_line(row, one):
        result = reading.settle(reading.combine(one.first, one.second, one.parts), 1.0, about)
        return dict(id=row["id"], lens=dataclasses.astuple(result.lens), is_room=result.is_room,
                    **{name: math.exp(way(one)[0] + centre) for name, way in WAYS.items()})

    def stretch_line(row, shape, one):
        answer = reading.combine(one.first, one.second, one.parts)
        result = reading.settle(answer, shape, about)
        return dict(id=row["id"], stretch=dataclasses.astuple(result.stretch), spread=answer.shape_spread, verdict=result.verdict,
                    **{name: shape / math.exp(metrics.straighten(way(one)[1], leans[name])) for name, way in WAYS.items()})

    _, looks = exam.read_lenses(ask, root, photos["lens"])
    out = dict(tool="Farwall", bytes=about["bytes"], model=about["sha256"],
               lens=[lens_line(*pair) for pair in zip(photos["lens"], looks)], stretch={})
    rows = photos["stretch"] + photos["lens"]
    for stretch in exam.STRETCHES:
        shapes, looks = exam.read_stretched(ask, root, rows, stretch)
        out["stretch"][str(stretch)] = [stretch_line(*each) for each in zip(rows, shapes, looks)]
        print(f"asked about {len(rows)} files, stretch {stretch}", flush=True)
    looks = exam.look_at_all(ask, (exam.photo_of(root, r) for r in photos["other"]))
    out["no_rooms_known"] = [bool(a.room < about["room_at_least"]) for a in exam.answers(looks)]
    return out


# --- scoring --------------------------------------------------------------------------------------

def with_range(statistic, *columns, groups) -> list[float]:
    """The score, then the lowest and highest it may well be: 95 of 100 draws of photographers fall between."""
    return [round(float(v), 4) for v in (statistic(*columns), *metrics.interval(statistic, *columns, groups=groups, rounds=DRAWS))]


def score_lens(truth, people, read, low=None, high=None) -> dict:
    wide, said = truth <= VERY_WIDE, read <= VERY_WIDE
    out = dict(miss=with_range(lambda r, t: np.median(metrics.miss(r, t)), read, truth, groups=people),
               even_miss=with_range(metrics.even_miss, read, truth, groups=people),
               by_kind={kind: [round(median, 4), count] for kind, (median, count) in metrics.miss_by_kind(read, truth).items()},
               within_25=round(float((metrics.miss(read, truth) <= 0.25).mean()), 4),
               wide_rank=with_range(lambda r, w: metrics.ranking(-r[w], -r[~w]), read, wide, groups=people),
               wide_found=int((wide & said).sum()), wide_wrongly=int((~wide & said).sum()))
    if low is not None:
        out["in_range"] = with_range(np.mean, (low <= truth) & (truth <= high), groups=people)
    return out


def score_stretch(people, read: dict) -> dict:
    """`read` holds the stretch that was read from each file, for files widened by 1.0, 1.1 and so on."""
    return {str(s): dict(rank=with_range(lambda a, b: metrics.ranking(b, a), read[1.0], read[s], groups=people),
                         typical=round(float(np.median(read[s])), 3)) for s in read if s != 1.0}


def score(photos, answers: dict, about) -> tuple[dict, dict]:
    truth = np.array([r["f35"] for r in photos["lens"]], float)
    people = np.array([sources.person(r) for r in photos["lens"]])
    rows = photos["stretch"] + photos["lens"]
    groups = dict(all=np.arange(len(rows)), rooms=np.arange(len(photos["stretch"])),
                  lens_rooms=np.arange(len(photos["stretch"]), len(rows)))
    owners = np.array([sources.person(r) for r in rows])

    def column(lines, name, wanted):
        """One number for each photo, in the order of the photos."""
        by_id = {line["id"]: line[name] for line in lines}
        return np.array([by_id[r["id"]] for r in wanted], float)

    ours = answers["farwall"]
    lens = {name: score_lens(truth, people, column(a["lens"], "lens", photos["lens"])) for name, a in answers.items() if name != "farwall"}
    value, low, high = column(ours["lens"], "lens", photos["lens"]).T
    lens = dict(farwall=score_lens(truth, people, value, low, high), **lens, always=score_lens(truth, people, np.full(len(truth), ALWAYS)))

    def read(a, name="stretch"):
        got = {float(s): column(lines, name, rows) for s, lines in a["stretch"].items()}
        return {s: v[:, 0] if v.ndim == 2 else v for s, v in got.items()}
    stretch = {group: {name: score_stretch(owners[some], {s: v[some] for s, v in read(a).items()})
                       for name, a in answers.items() if a["stretch"]} for group, some in groups.items()}

    said = {float(s): np.array([line["verdict"] for line in lines]) for s, lines in ours["stretch"].items()}
    sure = column(ours["stretch"]["1.0"], "spread", rows)
    surest = sure <= np.quantile(sure, 1 / 3)
    verdicts = dict(called_wider={str(s): with_range(np.mean, v == "wider", groups=owners) for s, v in said.items()},
                    called_narrower={str(s): round(float((v == "narrower").mean()), 4) for s, v in said.items()},
                    surest_third=metrics.ranking(read(ours)[1.2][surest], read(ours)[1.0][surest]))
    ways = {name: dict(miss=float(np.median(metrics.miss(column(ours["lens"], name, photos["lens"]), truth))),
                       stretch_rank=metrics.ranking(read(ours, name)[1.2], read(ours, name)[1.0])) for name in WAYS}
    refused = [not line["is_room"] for line in ours["lens"]]
    counts = dict(lens_photos=len(truth), lens_people=len(set(people)), very_wide=int((truth <= VERY_WIDE).sum()),
                  stretch_photos=len(rows), stretch_people=len(set(owners)), no_rooms=len(ours["no_rooms_known"]),
                  no_rooms_people=len({sources.person(r) for r in photos["other"]}))
    sizes = {name: a["bytes"] for name, a in answers.items()}
    names = {name: a["tool"] for name, a in answers.items()}
    full = dict(model=dict(sha256=ours["model"], **about["made_from"]), counts=counts, names=names, bytes=sizes, lens=lens, stretch=stretch,
                verdicts=verdicts, ways=ways, doubt=dict(no_rooms_known=float(np.mean(ours["no_rooms_known"])), rooms_refused=float(np.mean(refused))))
    order = np.argsort(truth, kind="stable")
    page = dict(model=ours["model"], counts=counts, bytes=sizes, names=names,
                lens={name: {k: s[k] for k in ("miss", "even_miss", "wide_rank", "wide_found", "wide_wrongly")} for name, s in lens.items()},
                in_range=lens["farwall"]["in_range"], stretch={name: s["1.2"]["rank"] for name, s in stretch["all"].items()},
                called_wider={s: v[0] for s, v in verdicts["called_wider"].items()}, called_narrower=verdicts["called_narrower"],
                dots=[[round(float(v), 1) for v in (truth[i], value[i], low[i], high[i])] for i in order])
    return full, page


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    parser.add_argument("step", choices=("ask", "score"))
    parser.add_argument("--practice", action="store_true", help="use the validation photos")
    args = parser.parse_args()
    photos, folder = exam.final_test(args.data, args.practice)
    about = json.loads((served.CONTRACT / "model.json").read_text(encoding="utf8"))
    (folder / "answers").mkdir(parents=True, exist_ok=True)

    def write(name, content, **layout):
        (folder / name).write_text(json.dumps(content, **layout) + "\n", encoding="utf8", newline="\n")
    if args.step == "ask":
        write("answers/farwall.json", ask_farwall(args.data, photos, sources.gather(args.data), about))
        return
    answers = {f.stem: json.loads(f.read_text(encoding="utf8")) for f in sorted((folder / "answers").glob("*.json"))}
    if answers["farwall"]["model"] != about["sha256"]:
        raise SystemExit("answers/farwall.json comes from another model: run the `ask` step again")
    full, page = score(photos, answers, about)
    write("test.json", full, indent=1)
    write("page.json", page)
    print(json.dumps(full, indent=1))


if __name__ == "__main__":
    main()

"""Which pictures the model learns from, and the helper programs that make them.

Making a picture takes longer than learning from it, and Python threads hold each other up. So each
helper is a small program of its own. It writes finished batches to its standard output, and `Feed`
collects them. This file must not import torch: five helpers would each load all of it.

    python -m farwall.sources --data data --seed 3 > batches.raw
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading

import numpy as np

from . import data
from .geometry import FRAME

SHARES = "rounds=0.3,known=0.22,plain=0.4,other=0.08"
NATURAL = 0.5  # The share of pictures made for the second look.


def person_of(author: str) -> str:
    return hashlib.sha1(author.strip().lower().encode()).hexdigest()[:12]


def person(row: dict) -> str:
    """Who took this photo, as a short code. The code of a name is the same in every source."""
    return row.get("grp") or person_of(row["author"])


def gather(root: pathlib.Path) -> dict:
    """List every source on disk, with validation and test photographers taken out of training.

    Photos with a camera note are rare, so a third of those people are held out. Of the many Open Images
    photographers, 5 in 100 are kept for the final stretch test and 5 for validation.
    """
    def read(name):
        rooms = root / name / "rooms.json"
        chance = json.loads(rooms.read_text()) if rooms.exists() else {}
        rows = [r | dict(room=chance.get(str(r["id"]), [None, None])[0], indoors=chance.get(str(r["id"]), [None, 1])[1])
                for r in data.read_rows(root / name / "rows.jsonl")]
        return [r for r in rows if (root / name / "img" / f"{r['id']}.jpg").exists()]

    known = [r for r in read("commons") if r["room"] is not None]
    held_out = {r["grp"] for r in known if data.split_of(r["grp"]) != "train"}
    free = lambda rows: [r for r in rows if person_of(r["author"]) not in held_out]  # noqa: E731

    plain = [r for r in free(read("openimages")) if r["room"] is not None]
    kept = {split: [r for r in plain if data.split_of(person_of(r["author"]), 5, 5) == split] for split in ("test", "val")}
    held_out |= {person_of(r["author"]) for rows in kept.values() for r in rows}
    plain = free(plain)
    rounds = sorted((root / "polyhaven" / "img").glob("*.jpg"))
    rounds += [root / "panoramas" / "img" / f"{r['id']}.jpg" for r in free(read("panoramas"))]
    rounds = [p for p in rounds if p.stat().st_size > 20_000]
    return dict(
        known=[r for r in known if data.split_of(r["grp"]) == "train" and r["indoors"] >= 0.35],
        val=[r for r in known if data.split_of(r["grp"]) == "val" and r["room"] >= 0.5],
        val_other=[r for r in known if data.split_of(r["grp"]) == "val" and data.is_room(r["room"]) == 0],
        # Nobody has looked at these yet. `ml/results/test-photos.json` holds the ones that do show a room.
        test=[r for r in known if data.split_of(r["grp"]) == "test" and r["room"] >= 0.1],
        test_other=[r for r in known if data.split_of(r["grp"]) == "test" and data.is_room(r["room"]) == 0],
        plain_val=few_each([r for r in kept["val"] if r["room"] >= 0.6], 2),
        plain_test=few_each([r for r in kept["test"] if r["room"] >= 0.6], 2),
        plain=[r for r in plain if r["room"] >= 0.3],
        # A few "other" photos do show rooms. The scene classifier finds them.
        other=[r for r in free(read("openimages_other")) if (r["room"] or 0) < 0.1] + [r for r in plain if r["room"] < 0.02],
        rounds=[p for p in rounds if data.split_of(p.stem) != "val"],
        rounds_val=[p for p in rounds if data.split_of(p.stem) == "val"])


def few_each(rows, most: int) -> list[dict]:
    """At most this many photos per person, so nobody's style decides a score."""
    taken = collections.Counter()
    kept = []
    for row in rows:
        person = person_of(row["author"])
        if taken[person] < most:
            kept.append(row)
        taken[person] += 1
    return kept


def makers(root: pathlib.Path, lists: dict, pool: int, seed: int) -> dict:
    """One function per source: each call makes one picture, for the first look or the second, and its answer sheet."""
    panoramas = data.PanoramaPool(lists["rounds"], pool, seed)
    cumulative = data.balanced_by_lens(lists["known"])

    def rounds(rng, natural):
        panorama, path = panoramas.draw(rng)
        # Poly Haven's are all rooms. The Wikimedia ones include halls and churches.
        return data.from_panorama(rng, panorama, natural, room=1.0 if path.parent.parent.name == "polyhaven" else None)

    def known(rng, natural):
        row = lists["known"][data.draw(rng, cumulative)]
        photo = data.load(root / "commons" / "img" / f"{row['id']}.jpg")
        return data.from_known_lens(rng, photo, row["f35"], natural, room=data.is_room(row["room"]))

    def plain(rng, natural):
        row = lists["plain"][int(rng.integers(len(lists["plain"])))]
        photo = data.load(root / "openimages" / "img" / f"{row['id']}.jpg")
        return data.from_plain_photo(rng, photo, natural, room=data.is_room(row["room"]))

    def other(rng, natural):
        row = lists["other"][int(rng.integers(len(lists["other"])))]
        folder = "openimages_other" if row.get("other") else "openimages"
        return data.from_plain_photo(rng, data.load(root / folder / "img" / f"{row['id']}.jpg"), natural, room=0.0)

    made = dict(rounds=rounds, known=known, plain=plain, other=other)
    return {name: make for name, make in made.items() if lists[name]}


class Feed:
    """Batches from several helper programs, in the order they are ready."""

    def __init__(self, root, helpers=5, batch=64, shares=SHARES, natural=NATURAL, pool=6, seed=0):
        command = [sys.executable, "-m", "farwall.sources", "--data", str(root), "--batch", str(batch),
                   "--shares", shares, "--natural", str(natural), "--pool", str(pool)]
        lean = os.environ | dict(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
        self.batch, self.ready = batch, queue.Queue(maxsize=helpers + 2)
        self.helpers = [subprocess.Popen(command + ["--seed", str(seed * 100 + i)], stdout=subprocess.PIPE, env=lean,
                                         cwd=pathlib.Path(__file__).parents[1]) for i in range(helpers)]
        for helper in self.helpers:
            threading.Thread(target=self._collect, args=(helper,), daemon=True).start()

    def _collect(self, helper):
        while (item := read_batch(helper.stdout, self.batch)) is not None:
            self.ready.put(item)
        self.ready.put(None)

    def __iter__(self):
        while True:
            item = self.ready.get(timeout=300)
            if item is None:
                raise RuntimeError("a picture helper stopped; its message is above")
            yield item

    def close(self):
        for helper in self.helpers:
            helper.kill()


def read_batch(pipe, batch):
    """One batch from a pipe: pictures, answers, which answers are known, which pictures are for the second look.
    None when it ended.
    """
    width, height = FRAME
    pictures = np.empty((batch, height, width, 3), np.uint8)
    values, known = (np.empty((batch, len(data.TARGETS)), np.float32) for _ in range(2))
    natural = np.empty(batch, bool)
    for part in (pictures, values, known, natural):
        view, done = memoryview(part).cast("B"), 0
        while done < len(view):
            got = pipe.readinto(view[done:])
            if not got:
                return None
            done += got
    return pictures, values, known, natural


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=pathlib.Path, required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--shares", default=SHARES)
    parser.add_argument("--natural", type=float, default=NATURAL)
    parser.add_argument("--pool", type=int, default=6)
    args = parser.parse_args()
    data.cv2.setNumThreads(1)
    shares = {k: float(v) for k, v in (part.split("=") for part in args.shares.split(","))}
    made = makers(args.data, gather(args.data), args.pool, args.seed)
    try:
        for batch in data.batches(made, shares, args.batch, args.seed, args.natural):
            for part in batch:
                sys.stdout.buffer.write(part.tobytes())
    except OSError:
        pass  # The trainer is done and closed the pipe.


if __name__ == "__main__":
    main()

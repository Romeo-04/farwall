import json
import subprocess
import sys

import cv2
import numpy as np
import pytest

from farwall import data, sources
from farwall.geometry import FRAME


def people(split, count):
    """Made-up photographers that fall in one split."""
    names = (f"person {i}" for i in range(10_000))
    return [n for n in names if data.split_of(sources.person_of(n)) == split][:count]


@pytest.fixture
def root(tmp_path):
    """A tiny data folder: every source holds photos by train, validation and test people."""
    picture = np.random.default_rng(0).integers(0, 255, (300, 400, 3), np.uint8)
    everyone = [(split, name) for split in ("train", "val", "test") for name in people(split, 3)]
    for folder in ("commons", "openimages", "openimages_other", "panoramas"):
        (tmp_path / folder / "img").mkdir(parents=True)
        rows, rooms = [], {}
        for i, (_, name) in enumerate(everyone):
            row = dict(id=f"{folder}{i}", author=name, grp=sources.person_of(name), f35=13 + i)
            rows.append(row | (dict(other=True) if folder == "openimages_other" else {}))
            rooms[row["id"]] = [0.01 if folder == "openimages_other" else 0.9, 0.95]
            shape = np.tile(picture, (1, 2, 1))[:300, :600] if folder == "panoramas" else picture
            (tmp_path / folder / "img" / f"{row['id']}.jpg").write_bytes(cv2.imencode(".jpg", shape)[1].tobytes())
        (tmp_path / folder / "rows.jsonl").write_text("\n".join(map(json.dumps, rows)), encoding="utf8")
        if folder != "panoramas":
            (tmp_path / folder / "rooms.json").write_text(json.dumps(rooms))
    return tmp_path


def test_nobody_from_validation_or_test_is_in_training(root):
    lists = sources.gather(root)
    held_out = {sources.person_of(n) for split in ("val", "test") for n in people(split, 3)}
    author_of = {row["id"]: row["grp"] for folder in ("commons", "openimages", "openimages_other", "panoramas")
                 for row in data.read_rows(root / folder / "rows.jsonl")}
    for name in ("known", "plain", "other", "rounds"):
        ids = [getattr(item, "stem", None) or item["id"] for item in lists[name]]
        assert ids, name
        assert not {author_of[i] for i in ids} & held_out, name
    assert {r["grp"] for r in lists["val"]} == {sources.person_of(n) for n in people("val", 3)}


def test_a_photo_that_shows_a_room_is_not_taught_as_something_else(root):
    rooms = json.loads((root / "openimages_other" / "rooms.json").read_text())
    first = sources.gather(root)["other"][0]["id"]
    rooms[first] = [0.8, 0.95]
    (root / "openimages_other" / "rooms.json").write_text(json.dumps(rooms))
    assert first not in [r["id"] for r in sources.gather(root)["other"]]


@pytest.mark.parametrize("share", [0.0, 0.5, 1.0])
def test_helpers_deliver_whole_batches(root, share):
    feed = sources.Feed(root, helpers=2, batch=8, natural=share, pool=2)
    try:
        stream, marked = iter(feed), []
        for _ in range(5):
            pictures, values, known, natural = next(stream)
            assert pictures.shape == (8, FRAME[1], FRAME[0], 3) and pictures.std() > 5
            assert np.isfinite(values).all() and set(np.unique(known)) <= {0.0, 1.0}
            assert np.abs(values[:, 0]).max() < 1.2  # Lens, as a distance from 24 mm on a log scale.
            marked.append(natural.mean())
        assert abs(np.mean(marked) - share) < 0.35 and (0 < share < 1 or np.mean(marked) == share)
    finally:
        feed.close()


def test_a_helper_that_fails_is_noticed(tmp_path):
    feed = sources.Feed(tmp_path / "nothing here", helpers=1, batch=2, pool=1)
    with pytest.raises(RuntimeError):
        next(iter(feed))


def test_helpers_do_not_load_torch():
    code = "import sys, farwall.sources; sys.exit('torch' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code], cwd=sources.pathlib.Path(sources.__file__).parents[1]).returncode == 0

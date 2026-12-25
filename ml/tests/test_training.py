"""The training loop, the loss and the teacher, on networks and pictures small enough for a test."""

import json
import math
import types

import numpy as np
import pytest
import torch
from torch import nn

from farwall import data, model, train
from farwall.geometry import FRAME
from farwall.teacher import Teacher


def sheet(count=3, **known):
    """Answers of a model, the truth, and which truths are known. All zeros but the spreads."""
    out = torch.zeros(count, len(model.OUTPUTS))
    out[:, 5:] = 0.2
    values, weights = torch.zeros(count, len(data.TARGETS)), torch.zeros(count, len(data.TARGETS))
    for name in known:
        values[:, data.TARGETS.index(name)], weights[:, data.TARGETS.index(name)] = known[name], 1
    return out.requires_grad_(), values, weights


def pull(out, values, known, taught=None):
    """Which way the loss moves the shape and its spread, for each picture."""
    total, parts = model.loss(out, values, known, taught)
    slopes, = torch.autograd.grad(total, out)
    return -slopes[:, 1], -slopes[:, 6], parts


def test_only_known_answers_teach():
    out, values, known = sheet(shape=0.3)
    slopes, = torch.autograd.grad(model.loss(out, values, known)[0], out)
    taught = {model.OUTPUTS[i] for i in slopes.abs().sum(0).nonzero()[:, 0]}
    assert taught == {"shape", "shape_spread"}


def test_the_stated_spread_moves_to_the_typical_miss():
    out, values, known = sheet(shape=0.3)
    assert (pull(out, values, known)[1] > 0).all()  # 0.2 is too sure of itself when the answer is 0.3 off.
    out, values, known = sheet(shape=0.05)
    assert (pull(out, values, known)[1] < 0).all()


def test_a_taught_picture_follows_the_teacher_but_its_spread_follows_the_truth():
    out, values, known = sheet(shape=0.3)
    alone = pull(out, values, known)
    teacher_says = torch.tensor([-0.1, math.nan, 0.5])  # The first word disagrees with the truth, the second is missing.
    shape, spread, parts = pull(out, values, known, teacher_says)
    assert shape[0] < 0 < shape[2] and alone[0][0] > 0
    assert shape[1] == pytest.approx(float(alone[0][1]))
    torch.testing.assert_close(spread, alone[1])
    assert parts["taught"] > 0


def test_a_teacher_who_was_never_asked_changes_nothing():
    out, values, known = sheet(shape=0.3)
    silent = torch.full((3,), math.nan)
    assert model.loss(out, values, known, silent)[0] == model.loss(out, values, known)[0]


def test_the_teacher_gives_a_shape_and_a_spread():
    teacher = Teacher(pretrained=False).eval()
    with torch.no_grad():
        rows = teacher(torch.rand(2, 3, FRAME[1], FRAME[0]))
    assert rows.shape == (2, 2) and rows.dtype == torch.float32
    assert (rows[:, 0] == 0).all() and (rows[:, 1] == 1).all()  # Before training it says "square" and "no idea".


class Tiny(nn.Module):
    """Says how bright a picture is."""

    def __init__(self, width, pretrained=True):
        super().__init__()
        self.settings = dict(width=width)
        self.eyes, self.head = nn.Conv2d(3, width, 1), nn.Linear(width, 1)

    def forward(self, pictures):
        return self.head(self.eyes(pictures).mean((2, 3)))


@pytest.fixture(autouse=True)
def disk(monkeypatch):
    """How full this computer's disk is must not decide a test."""
    disk = types.SimpleNamespace(free=1e10)
    monkeypatch.setattr(train.shutil, "disk_usage", lambda folder: disk)
    return disk


def learn(folder, scores, **settings):
    """Thirty steps with an exam after every ten. The marks are made up."""
    rng, seen = np.random.default_rng(0), []

    def feed():
        while True:
            light = rng.integers(0, 256, 8)
            yield np.broadcast_to(light[:, None, None, None], (8, 6, 6, 3)).astype(np.uint8), np.float32(light / 255), light > 128

    def judge(tiny, pictures, light, bright):
        seen.append((len(pictures), float(pictures.min()), float(pictures.max())))
        total = (tiny(pictures)[:, 0] - light).abs().mean()
        return total, dict(light=float(total.detach()))

    torch.manual_seed(0)
    marks = iter(scores)
    train.learn(Tiny(4), feed(), judge, lambda ask: dict(score=next(marks), read=ask(np.zeros((1, 6, 6, 3), np.uint8)).item()),
                folder, steps=30, rate=1.0, eyes_rate=0.5, exam_every=10, notes=dict(taught_by="somebody"), **settings)
    return seen, [json.loads(line) for line in (folder / "log.jsonl").read_text().splitlines()]


def test_the_best_version_is_kept_and_not_the_last(tmp_path):
    seen, log = learn(tmp_path / "run", scores=[0.5, 0.2, 0.4])
    assert [line["step"] for line in log] == [10, 20, 30] and log[-1]["loss_light"] < 0.7 * log[0]["loss_light"]
    best, kept = train.open_kept(Tiny, tmp_path / "run" / "best.pt")
    assert kept["step"] == 20 and kept["marks"]["score"] == 0.2 and kept["notes"] == dict(taught_by="somebody")
    # What was kept is what was graded.
    assert best(torch.zeros(1, 3, 6, 6)).item() == pytest.approx(log[1]["read"])
    assert train.open_kept(Tiny, tmp_path / "run" / "last.pt")[1]["step"] == 30
    assert {count for count, _, _ in seen} == {8} and all(0 <= low <= high <= 1.6 for _, low, high in seen)


def test_training_stops_before_the_disk_is_full_and_keeps_what_it_has(tmp_path, disk):
    disk.free = 1e8
    _, log = learn(tmp_path / "run", scores=[0.5])
    assert [line["step"] for line in log] == [10]
    assert sorted(f.name for f in (tmp_path / "run").iterdir()) == ["best.pt", "last.pt", "log.jsonl"]


def test_a_batch_can_be_worked_through_in_slices(tmp_path):
    seen, sliced = learn(tmp_path / "sliced", scores=[0.5, 0.2, 0.4], slices=2)
    _, whole = learn(tmp_path / "whole", scores=[0.5, 0.2, 0.4])
    assert len(seen) == 60 and {count for count, _, _ in seen} == {4}
    for one, other in zip(sliced, whole):  # The lessons are the same, and only the light is drawn anew.
        assert one["loss_light"] == pytest.approx(other["loss_light"], rel=0.25)

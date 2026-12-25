"""Train one model and keep the version that reads the validation photos best.

    python -m farwall.train --data data --run runs/01 --steps 12000

With `--teacher runs/teacher/best.pt` it learns shapes from a far larger network: see `farwall/teacher.py`.
"""

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import pathlib
import shutil
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # Its 20 threads would reserve 0.6 GB and do nothing here.

import numpy as np  # noqa: E402
import torch  # noqa: E402

from . import exam, sources  # noqa: E402
from .model import Reader, loss  # noqa: E402

LEAST_DISK = 0.4e9  # Bytes. With less than this left, training stops instead of filling the disk.


def to_tensor(pictures, device):
    """BGR bytes from OpenCV to RGB floats, one colour after the other in memory.

    Without `contiguous` the colours stay side by side, and this graphics card then trains 7 times slower.
    """
    batch = torch.from_numpy(np.ascontiguousarray(pictures)).to(device)
    return batch.permute(0, 3, 1, 2).flip(1).contiguous().float().div_(255)


def recolor(batch):
    """Light, contrast, colour cast and black-and-white, drawn anew for each picture."""
    def spread(low, high, *shape):
        return torch.empty(len(batch), *shape, 1, 1, device=batch.device).uniform_(low, high)
    def some(share):
        return torch.rand(len(batch), 1, 1, 1, device=batch.device) < share
    batch = batch * spread(0.7, 1.3, 1) * (1 + spread(-0.12, 0.12, 3))
    middle = batch.mean((1, 2, 3), keepdim=True)
    batch = torch.where(some(0.5), (batch - middle) * spread(0.7, 1.35, 1) + middle, batch).clamp(0, 1)
    batch = torch.where(some(0.3), batch ** spread(0.7, 1.5, 1), batch)
    return torch.where(some(0.1), batch.mean(1, keepdim=True), batch)


def answers(model, device, group=32):
    @torch.no_grad()
    def answer(pictures):
        parts = [model(to_tensor(pictures[i:i + group], device)).float().cpu().numpy()
                 for i in range(0, len(pictures), group)]
        return np.concatenate(parts)
    return answer


def keep(kept: dict, file: pathlib.Path):
    """Written beside the old version first, so that a full disk never costs the best one so far."""
    beside = file.with_suffix(".new")
    torch.save(kept, beside)
    beside.replace(file)


def learn(model, feed, judge, grade, run: pathlib.Path, *, steps, rate, eyes_rate, slices=1, minutes=math.inf,
          exam_every=750, notes=None):
    """Work through the batches, and keep a running average of the weights: it reads better than the weights do.

    `judge(model, pictures, values, known, natural)` returns the loss in one number and in parts. `grade(ask)`
    returns marks, among them a `score`, the lower the better. `best.pt` holds the version with the best score,
    `last.pt` the newest. `eyes_rate` slows down the part that has seen many pictures before.
    """
    device = next(model.parameters()).device.type
    average = copy.deepcopy(model).eval().requires_grad_(False)
    slow, fast = ([v for v in m.state_dict().values() if v.dtype.is_floating_point] for m in (average, model))
    eyes = {id(p) for p in model.eyes.parameters()}
    groups = [dict(params=[p for p in model.parameters() if (id(p) in eyes) == inside and (p.ndim > 1) == decays],
                   scale=eyes_rate if inside else 1.0, weight_decay=0.03 if decays else 0.0)
              for inside in (True, False) for decays in (True, False)]
    optimizer = torch.optim.AdamW(groups, lr=rate, fused=device == "cuda")
    run.mkdir(parents=True, exist_ok=True)

    started, best, sums, exams = time.time(), math.inf, {}, 0.0
    for step, batch in enumerate(feed, 1):
        spent = (time.time() - started) / 60
        progress = max(step / steps, spent / minutes)
        now = rate * min(1, step / 400) * (0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * min(1, progress))))
        for group in optimizer.param_groups:
            group["lr"] = now * group["scale"]
        model.train()
        optimizer.zero_grad(set_to_none=True)
        for pictures, *sheet in zip(*(np.array_split(a, slices) for a in batch)):
            total, parts = judge(model, recolor(to_tensor(pictures, device)), *(torch.from_numpy(a).to(device) for a in sheet))
            (total * len(pictures) / len(batch[0])).backward()
            for name, part in parts.items():
                sums[name] = sums.get(name, 0) + part / slices
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        with torch.no_grad():
            torch._foreach_lerp_(slow, fast, 1 - min(0.999, step / (step + 20)))

        done = progress >= 1
        if step % exam_every == 0 or done:
            paused = time.time()
            marks = grade(answers(average, device))
            exams += time.time() - paused
            line = dict(step=step, minutes=round(spent, 1), per_second=round(step * len(batch[0]) / (time.time() - started - exams)),
                        **marks, **{f"loss_{k}": v / exam_every for k, v in sums.items()})
            with (run / "log.jsonl").open("a", encoding="utf8") as log:
                log.write(json.dumps(line) + "\n")
            print(" ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in line.items()), flush=True)
            sums = {}
            kept = dict(settings=average.settings, weights=average.state_dict(), step=step, marks=marks, notes=notes or {})
            if marks["score"] < best:
                best = marks["score"]
                keep(kept, run / "best.pt")
            keep(kept, run / "last.pt")
            if shutil.disk_usage(run).free < LEAST_DISK:
                print("stopping: the disk is nearly full", flush=True)
                break
        if done:
            break
    print(f"DONE best score {best:.4f}, {(time.time() - started) / 60:.1f} min", flush=True)


def options(description, **defaults) -> argparse.ArgumentParser:
    """What every training run can be told."""
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=pathlib.Path, required=True)
    parser.add_argument("--run", type=pathlib.Path, required=True)
    parser.add_argument("--start-from", type=pathlib.Path, help="a best.pt to continue from")
    parser.add_argument("--steps", type=int)
    parser.add_argument("--minutes", type=float, default=math.inf, help="stop early, for equal-time comparisons")
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--slices", type=int, help="work through each batch in this many parts, to save memory")
    parser.add_argument("--rate", type=float)
    parser.add_argument("--exam-every", type=int, default=750)
    parser.add_argument("--shares", help="how much each source gives")
    parser.add_argument("--natural", type=float, help="the share of pictures made for the second look")
    parser.add_argument("--helpers", type=int, default=5, help="programs that make pictures")
    parser.add_argument("--seed", type=int, default=0)
    parser.set_defaults(**defaults)
    return parser


def open_kept(kind, file: pathlib.Path):
    """The network that a run has kept, and what else it wrote down."""
    kept = torch.load(file, map_location="cpu", weights_only=True)
    model = kind(**kept["settings"], pretrained=False)
    model.load_state_dict(kept["weights"])
    return model, kept


def main():
    parser = options(__doc__, steps=12000, slices=1, rate=1e-3, shares=sources.SHARES, natural=sources.NATURAL)
    parser.add_argument("--backbone", default="mobilenetv4_conv_medium.e500_r256_in1k")
    parser.add_argument("--teacher", type=pathlib.Path, help="the best.pt of a run of farwall.teacher")
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    lists = sources.gather(args.data)
    print({k: len(v) for k, v in lists.items()}, device, flush=True)
    photos = exam.Validation(args.data, lists)
    model = open_kept(Reader, args.start_from)[0] if args.start_from else Reader(args.backbone)
    teacher, notes = None, {}
    if args.teacher:
        from .teacher import Teacher
        teacher, kept = open_kept(Teacher, args.teacher)
        teacher, notes = teacher.to(device).eval().requires_grad_(False), dict(taught_by=kept["settings"]["backbone"])

    def judge(model, pictures, values, known, natural):
        taught = None
        if teacher and natural.any():
            taught = torch.full(natural.shape, math.nan, device=device)
            taught[natural] = teacher(pictures[natural])[:, 0]
        return loss(model(pictures), values, known, taught)

    def grade(ask):
        marks = photos.grade(ask)
        # The lens miss, and how often a stretch pair is ranked wrongly.
        return dict(score=marks["lens_miss"] + 0.5 * (1 - marks["stretch_rank"]), **marks)

    feed = sources.Feed(args.data.resolve(), args.helpers, args.batch, args.shares, args.natural, seed=args.seed)
    try:
        # Plain memory layout and full precision: 3 to 4 times faster here than the usual tricks.
        learn(model.to(device), feed, judge, grade, args.run, steps=args.steps, rate=args.rate, eyes_rate=0.4, slices=args.slices,
              minutes=args.minutes, exam_every=args.exam_every, notes=notes)
    finally:
        feed.close()


if __name__ == "__main__":
    main()

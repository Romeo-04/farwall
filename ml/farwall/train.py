"""Train one model and keep the version that reads the validation photos best.

    python -m farwall.train --data data --run runs/01 --steps 12000
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
import math
import os
import pathlib
import shutil
import time

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # Its 20 threads would reserve 0.6 GB and do nothing here.

import numpy as np  # noqa: E402
import torch  # noqa: E402

from . import data, geometry as g, metrics, reading, sources  # noqa: E402
from .model import Reader, loss  # noqa: E402


class Exam:
    """The same validation photos every time: real photos as taken, and matched stretch pairs."""

    def __init__(self, root, lists):
        self.root, self.rows, self.pairs = root, lists["val"], lists["plain_val"]
        rng = np.random.default_rng(1)
        made = [data.from_panorama(rng, data.load(path)) for path in lists["rounds_val"] for _ in range(3)]
        self.made = np.stack([picture for picture, _ in made])
        self.made_truth = np.stack([values for _, (values, _) in made])

    def grade(self, ask) -> dict:
        photos = lambda: (data.load(self.root / "commons" / "img" / f"{r['id']}.jpg") for r in self.rows)  # noqa: E731
        read = read_all(ask, photos())
        truth = np.array([r["f35"] for r in self.rows], float)
        lens, spread = (np.array([getattr(r, name) for r in read]) for name in ("lens_mm", "lens_spread"))
        off, wide = metrics.miss(lens, truth), truth <= 20

        scores, once, off_shape, sure = {}, {}, [], []
        for s in (1.0, 1.2):
            cuts, frames = [], []

            def one_by_one():
                for photo, crop in self.matched(s):  # noqa: B023
                    cuts.append(crop)  # noqa: B023
                    frames.append(g.squeeze(photo))  # noqa: B023
                    yield photo

            read = read_all(ask, one_by_one())
            file_shape = np.array([c.file_shape for c in cuts])
            scores[s] = file_shape / np.array([r.true_shape for r in read])
            once[s] = file_shape / np.exp(ask(np.stack(frames))[:, 1])
            off_shape.append(np.log(scores[s] / s))
            sure.append([r.shape_spread for r in read])
        off_shape, sure = np.concatenate(off_shape), np.concatenate(sure)
        made = ask(self.made)
        return dict(lens_miss=float(np.median(off)), within_25=float((off <= 0.25).mean()),
                    wide_rank=metrics.ranking(-lens[wide], -lens[~wide]),
                    lens_lean=float(np.median(np.log(lens / truth))),
                    stretch_rank=metrics.ranking(scores[1.2], scores[1.0]),
                    stretch_rank_once=metrics.ranking(once[1.2], once[1.0]),
                    shape_miss=float(np.median(np.abs(off_shape))),
                    lens_cover=metrics.coverage(np.log(lens / truth), spread, 0.8),
                    shape_cover=metrics.coverage(off_shape, sure, 0.8),
                    made_lens_miss=float(np.median(np.abs(made[:, 0] - self.made_truth[:, 0]))),
                    made_shape_miss=float(np.median(np.abs(made[:, 1] - self.made_truth[:, 1]))))

    def matched(self, stretch):
        """Validation photos cut so that the file's shape says nothing about the stretch."""
        for row in self.pairs:
            photo = data.load(self.root / "openimages" / "img" / f"{row['id']}.jpg")
            crop = metrics.matched_crop(photo.shape[1] / photo.shape[0], int(row["id"], 16), stretch)
            yield cut_out(photo, crop), crop


def read_all(ask, photos, group=24) -> list[reading.Reading]:
    """Reads any number of photos, a few in memory at a time."""
    photos, out = iter(photos), []
    while some := list(itertools.islice(photos, group)):
        out += reading.read(ask, some)
    return out


def cut_out(photo, crop: metrics.Crop):
    height, width = photo.shape[:2]
    w, h = round(width * crop.width), round(height * crop.height)
    x, y = (width - w) // 2, (height - h) // 2
    return photo[y:y + h, x:x + w].copy()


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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=pathlib.Path, required=True)
    parser.add_argument("--run", type=pathlib.Path, required=True)
    parser.add_argument("--backbone", default="mobilenetv4_conv_medium.e500_r256_in1k")
    parser.add_argument("--start-from", type=pathlib.Path, help="a best.pt to continue from")
    parser.add_argument("--steps", type=int, default=12000)
    parser.add_argument("--minutes", type=float, default=1e9, help="stop early, for equal-time comparisons")
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--slices", type=int, default=1, help="work through each batch in this many parts, to save memory")
    parser.add_argument("--rate", type=float, default=1e-3)
    parser.add_argument("--exam-every", type=int, default=750)
    parser.add_argument("--shares", default=sources.SHARES)
    parser.add_argument("--helpers", type=int, default=5, help="programs that make pictures")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    args.run.mkdir(parents=True, exist_ok=True)
    log = (args.run / "log.jsonl").open("a", encoding="utf8")

    lists = sources.gather(args.data)
    print({k: len(v) for k, v in lists.items()}, device, flush=True)
    exam = Exam(args.data, lists)
    feed = sources.Feed(args.data.resolve(), args.helpers, args.batch, args.shares, seed=args.seed)

    if args.start_from:
        kept = torch.load(args.start_from, map_location="cpu", weights_only=True)
        model = Reader(**kept["settings"], pretrained=False)
        model.load_state_dict(kept["weights"])
    else:
        model = Reader(args.backbone)
    model = model.to(device)  # Plain layout and full precision: 3 to 4 times faster here than the usual tricks.
    average = copy.deepcopy(model).eval().requires_grad_(False)
    slow, fast = ([v for v in m.state_dict().values() if v.dtype.is_floating_point] for m in (average, model))
    eyes = {id(p) for p in model.eyes.parameters()}
    groups = [dict(params=[p for p in model.parameters() if (id(p) in eyes) == inside and (p.ndim > 1) == decays],
                   scale=0.4 if inside else 1.0, weight_decay=0.03 if decays else 0.0)
              for inside in (True, False) for decays in (True, False)]
    optimizer = torch.optim.AdamW(groups, lr=args.rate, fused=device == "cuda")

    started, best, sums, exams = time.time(), math.inf, {}, 0.0
    for step, (pictures, values, known) in enumerate(feed, 1):
        spent = (time.time() - started) / 60
        progress = max(step / args.steps, spent / args.minutes)
        rate = args.rate * min(1, step / 400) * (0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * min(1, progress))))
        for group in optimizer.param_groups:
            group["lr"] = rate * group["scale"]
        model.train()
        optimizer.zero_grad(set_to_none=True)
        for some in zip(*(np.array_split(a, args.slices) for a in (pictures, values, known))):
            out = model(recolor(to_tensor(some[0], device)))
            total, parts = loss(out, *(torch.from_numpy(a).to(device) for a in some[1:]))
            (total * len(some[0]) / len(pictures)).backward()
            for name, part in parts.items():
                sums[name] = sums.get(name, 0) + part / args.slices
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        with torch.no_grad():
            keep = min(0.999, step / (step + 20))
            torch._foreach_lerp_(slow, fast, 1 - keep)

        done = progress >= 1
        if step % args.exam_every == 0 or done:
            paused = time.time()
            marks = exam.grade(answers(average, device))
            exams += time.time() - paused
            # The lens miss, and how often a stretch pair is ranked wrongly.
            score = marks["lens_miss"] + 0.5 * (1 - marks["stretch_rank"])
            line = dict(step=step, minutes=round(spent, 1), per_second=round(step * args.batch / (time.time() - started - exams)),
                        score=score, **marks, **{f"loss_{k}": v / args.exam_every for k, v in sums.items()})
            log.write(json.dumps(line) + "\n")
            log.flush()
            print(" ".join(f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}" for k, v in line.items()), flush=True)
            sums = {}
            if score < best:
                best = score
                torch.save(dict(settings=average.settings, weights=average.state_dict(), step=step, marks=marks),
                           args.run / "best.pt")
            torch.save(dict(settings=average.settings, weights=average.state_dict(), step=step, marks=marks),
                       args.run / "last.pt")
            if shutil.disk_usage(args.run).free < 0.8e9:
                print("stopping: less than 0.8 GB of disk left", flush=True)
                break
        if done:
            break
    feed.close()
    print(f"DONE best score {best:.4f}, {(time.time() - started) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()

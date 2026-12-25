"""Train one model and keep the version that reads the validation photos best.

    python -m farwall.train --data data --run runs/01 --steps 12000
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import pathlib
import shutil
import time

import numpy as np
import torch

from . import data, geometry as g, metrics
from .model import Reader, loss


def gather(root: pathlib.Path):
    """List every source on disk, with validation and test photographers taken out of training."""
    def read(name):
        rooms = root / name / "rooms.json"
        chance = json.loads(rooms.read_text()) if rooms.exists() else {}
        rows = [r | dict(room=chance.get(str(r["id"]), [None, None])[0], indoors=chance.get(str(r["id"]), [None, 1])[1])
                for r in data.read_rows(root / name / "rows.jsonl")]
        return [r for r in rows if (root / name / "img" / f"{r['id']}.jpg").exists()]

    known = [r for r in read("commons") if r["room"] is not None]
    held_out = {r["grp"] for r in known if data.split_of(r["grp"]) != "train"}

    def is_free(row):
        person = hashlib.sha1(row["author"].strip().lower().encode()).hexdigest()[:12]
        return person not in held_out and data.split_of(person) == "train"

    plain = [r for r in read("openimages") if is_free(r) and r["room"] is not None]
    other = [r for r in read("openimages_other") if is_free(r)]
    rounds = [p for folder in ("polyhaven", "panoramas") for p in sorted((root / folder / "img").glob("*.jpg"))]
    rounds = [p for p in rounds if p.stat().st_size > 20_000]
    return dict(
        known=[r for r in known if data.split_of(r["grp"]) == "train" and r["indoors"] >= 0.35],
        val=[r for r in known if data.split_of(r["grp"]) == "val" and r["room"] >= 0.5],
        plain=[r for r in plain if r["room"] >= 0.3],
        other=other + [r for r in plain if r["room"] < 0.02],
        rounds=[p for p in rounds if data.split_of(p.stem) != "val"],
        rounds_val=[p for p in rounds if data.split_of(p.stem) == "val"])


def sources(root, lists, pool, seed):
    """One function per source: each call makes one picture and its answer sheet."""
    teacher = root / "openimages" / "teacher.json"
    taught = json.loads(teacher.read_text()) if teacher.exists() else {}
    panoramas = data.PanoramaPool(lists["rounds"], pool, seed)
    cumulative = data.balanced_by_lens(lists["known"])

    def rounds(rng):
        panorama, path = panoramas.draw(rng)
        # Poly Haven's are all rooms. The Wikimedia ones include halls and churches.
        return data.from_panorama(rng, panorama, room=1.0 if path.parent.parent.name == "polyhaven" else None)

    def known(rng):
        row = lists["known"][data.draw(rng, cumulative)]
        photo = data.load(root / "commons" / "img" / f"{row['id']}.jpg")
        return data.from_known_lens(rng, photo, row["f35"], room=data.is_room(row["room"]))

    def plain(rng):
        row = lists["plain"][int(rng.integers(len(lists["plain"])))]
        photo = data.load(root / "openimages" / "img" / f"{row['id']}.jpg")
        return data.from_plain_photo(rng, photo, lens_mm=taught.get(row["id"]), room=data.is_room(row["room"]))

    def other(rng):
        row = lists["other"][int(rng.integers(len(lists["other"])))]
        folder = "openimages_other" if row.get("other") else "openimages"
        return data.from_plain_photo(rng, data.load(root / folder / "img" / f"{row['id']}.jpg"), room=0.0)

    made = dict(rounds=rounds, known=known, plain=plain, other=other)
    return {name: make for name, make in made.items() if lists[name]}


class Exam:
    """The same validation pictures every time: real photos as taken, and matched stretch pairs."""

    def __init__(self, root, lists):
        self.rows = lists["val"]
        photos = [data.load(root / "commons" / "img" / f"{r['id']}.jpg") for r in self.rows]
        self.lens = np.array([r["f35"] for r in self.rows], float)
        self.shape = np.array([p.shape[1] / p.shape[0] for p in photos])
        self.plain = np.stack([g.squeeze(p) for p in photos])
        self.cuts = {s: [metrics.matched_crop(shape, r["id"], s) for shape, r in zip(self.shape, self.rows)]
                     for s in (1.0, 1.2)}
        self.cut = {s: np.stack([cut_out(p, c) for p, c in zip(photos, cuts)]) for s, cuts in self.cuts.items()}
        rng = np.random.default_rng(1)
        made = [data.from_panorama(rng, data.load(path)) for path in lists["rounds_val"] for _ in range(3)]
        self.made = np.stack([picture for picture, _ in made])
        self.made_truth = np.stack([values for _, (values, _) in made])

    def grade(self, answer) -> dict:
        out = answer(self.plain)
        lens = np.exp(out[:, 0] + data.LENS_CENTRE)
        off = metrics.miss(lens, self.lens)
        wide = self.lens <= 20
        scores = {}
        for s in (1.0, 1.2):
            true_shape = np.exp(answer(self.cut[s])[:, 1])
            scores[s] = np.array([c.file_shape for c in self.cuts[s]]) / true_shape
        shape_off = metrics.miss(np.exp(out[:, 1]), self.shape)
        made = answer(self.made)
        return dict(lens_miss=float(np.median(off)), within_25=float((off <= 0.25).mean()),
                    lens_lean=float(np.median(np.log(lens / self.lens))),
                    made_lens_miss=float(np.median(np.abs(made[:, 0] - self.made_truth[:, 0]))),
                    made_shape_miss=float(np.median(np.abs(made[:, 1] - self.made_truth[:, 1]))),
                    wide_rank=metrics.ranking(-lens[wide], -lens[~wide]),
                    shape_miss=float(np.median(shape_off)), stretch_rank=metrics.ranking(scores[1.2], scores[1.0]),
                    lens_cover=metrics.coverage(np.log(lens / self.lens), out[:, 5], 0.8),
                    shape_cover=metrics.coverage(out[:, 1] - np.log(self.shape), out[:, 6], 0.8))


def cut_out(photo, crop: metrics.Crop):
    height, width = photo.shape[:2]
    w, h = round(width * crop.width), round(height * crop.height)
    x, y = (width - w) // 2, (height - h) // 2
    return g.squeeze(photo[y:y + h, x:x + w])


def to_tensor(pictures, device):
    """BGR bytes from OpenCV to RGB floats."""
    batch = torch.from_numpy(np.ascontiguousarray(pictures[..., ::-1])).to(device, non_blocking=True)
    return batch.permute(0, 3, 1, 2).float().div_(255)


def answers(model, device):
    @torch.no_grad()
    def answer(pictures):
        parts = [model(to_tensor(pictures[i:i + 64], device)).float().cpu().numpy() for i in range(0, len(pictures), 64)]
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
    parser.add_argument("--rate", type=float, default=1e-3)
    parser.add_argument("--exam-every", type=int, default=750)
    parser.add_argument("--shares", default="rounds=0.4,known=0.25,plain=0.27,other=0.08")
    parser.add_argument("--pool", type=int, default=50)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    args.run.mkdir(parents=True, exist_ok=True)
    log = (args.run / "log.jsonl").open("a", encoding="utf8")

    lists = gather(args.data)
    print({k: len(v) for k, v in lists.items()}, device, flush=True)
    exam = Exam(args.data, lists)
    shares = {k: float(v) for k, v in (part.split("=") for part in args.shares.split(","))}
    mixer = data.Mixer(sources(args.data, lists, args.pool, args.seed), shares, args.batch, args.seed, args.threads)

    if args.start_from:
        kept = torch.load(args.start_from, map_location="cpu", weights_only=True)
        model = Reader(**kept["settings"], pretrained=False)
        model.load_state_dict(kept["weights"])
    else:
        model = Reader(args.backbone)
    model = model.to(device)  # Plain layout and full precision: 3 to 4 times faster here than the usual tricks.
    average = copy.deepcopy(model).eval().requires_grad_(False)
    eyes = {id(p) for p in model.eyes.parameters()}
    groups = [dict(params=[p for p in model.parameters() if (id(p) in eyes) == inside and (p.ndim > 1) == decays],
                   scale=0.4 if inside else 1.0, weight_decay=0.03 if decays else 0.0)
              for inside in (True, False) for decays in (True, False)]
    optimizer = torch.optim.AdamW(groups, lr=args.rate, fused=device == "cuda")

    started, best, sums = time.time(), math.inf, {}
    for step, (pictures, values, known) in enumerate(mixer, 1):
        spent = (time.time() - started) / 60
        progress = max(step / args.steps, spent / args.minutes)
        rate = args.rate * min(1, step / 400) * (0.02 + 0.98 * 0.5 * (1 + math.cos(math.pi * min(1, progress))))
        for group in optimizer.param_groups:
            group["lr"] = rate * group["scale"]
        model.train()
        out = model(to_tensor(pictures, device))
        total, parts = loss(out, torch.from_numpy(values).to(device), torch.from_numpy(known).to(device))
        optimizer.zero_grad(set_to_none=True)
        total.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        with torch.no_grad():
            keep = min(0.999, step / (step + 20))
            for slow, fast in zip(average.state_dict().values(), model.state_dict().values()):
                if slow.dtype.is_floating_point:
                    slow.lerp_(fast, 1 - keep)
                else:
                    slow.copy_(fast)
        for name, part in parts.items():
            sums[name] = sums.get(name, 0) + part

        done = progress >= 1
        if step % args.exam_every == 0 or done:
            marks = exam.grade(answers(average, device))
            # Both halves count the same: the lens miss, and how often a stretch pair is ranked wrongly.
            score = marks["lens_miss"] + 0.5 * (1 - marks["stretch_rank"]) + 0.5 * marks["shape_miss"]
            line = dict(step=step, minutes=round(spent, 1), per_second=round(step * args.batch / (time.time() - started)),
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
            if shutil.disk_usage(args.run).free < 2.5e9:
                print("stopping: less than 2.5 GB of disk left", flush=True)
                break
        if done:
            break
    mixer.close()
    print(f"DONE best score {best:.4f}, {(time.time() - started) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()

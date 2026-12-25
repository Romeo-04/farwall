"""A network ten times larger that reads nothing but shapes, to teach the small one.

    python -m farwall.teacher --data data --run runs/teacher

It starts from the small DINOv2 (Oquab and others, 2023, Apache-2.0), which has seen 142 million pictures.
It only learns the second look: parts of photos that look natural in the frame, or nearly. With 25 million
numbers it is too large for a web page. What the small network gets from it is a calmer answer: two parts
that look alike can have quite different true shapes, and the teacher says what is typical for both.
"""

from __future__ import annotations

import pathlib

import timm
import torch
from torch import nn

from . import exam, sources
from .model import MEAN, STD, mean_known, unlikely
from .train import learn, open_kept, options

SIZE = (224, 294)  # Height and width. The frame, drawn out to whole tiles of 14 pixels.


class Teacher(nn.Module):
    """Takes RGB pictures in 0..1 at the squeezed frame. Returns the true shape, as a log, and its spread."""

    def __init__(self, backbone="vit_small_patch14_dinov2.lvd142m", pretrained=True):
        super().__init__()
        self.settings = dict(backbone=backbone)
        self.eyes = timm.create_model(backbone, pretrained=pretrained, num_classes=0, global_pool="", img_size=SIZE)
        rows, columns = self.eyes.patch_embed.grid_size
        self.neck = nn.Sequential(nn.Conv2d(self.eyes.num_features, 128, 3, stride=2, padding=1, bias=False),
                                  nn.BatchNorm2d(128), nn.GELU())
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.1), nn.Linear(128 * ((rows + 1) // 2) * ((columns + 1) // 2), 256),
                                  nn.GELU(), nn.Dropout(0.1), nn.Linear(256, 2))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1))

    def forward(self, pictures):
        pictures = nn.functional.interpolate((pictures - self.mean) / self.std, SIZE, mode="bilinear", align_corners=False)
        with torch.autocast(pictures.device.type, dtype=torch.bfloat16, enabled=pictures.device.type == "cuda"):
            tiles = self.eyes.forward_features(pictures)[:, self.eyes.num_prefix_tokens:]
            out = self.head(self.neck(tiles.transpose(1, 2).unflatten(2, self.eyes.patch_embed.grid_size)))
        shape, spread = out.float().unbind(1)
        return torch.stack([shape, spread.clamp(-5, 1).exp()], 1)


def judge(model, pictures, values, known, natural):
    shape, spread = model(pictures).unbind(1)
    total = mean_known(unlikely(shape, spread, values[:, 1]), known[:, 1])
    return total, dict(shape=float(total.detach()))


def main():
    args = options(__doc__, steps=16000, slices=2, rate=5e-4, shares="rounds=0.12,known=0.16,plain=0.62,other=0.1",
                   natural=1.0).parse_args()
    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = open_kept(Teacher, args.start_from)[0] if args.start_from else Teacher()
    photos = exam.Validation(args.data, sources.gather(args.data))
    feed = sources.Feed(args.data.resolve(), args.helpers, args.batch, args.shares, args.natural, seed=args.seed)
    try:
        learn(model.to(device), feed, judge, photos.grade_parts, args.run, steps=args.steps, rate=args.rate, eyes_rate=0.06,
              slices=args.slices, minutes=args.minutes, exam_every=args.exam_every)
    finally:
        feed.close()


if __name__ == "__main__":
    main()

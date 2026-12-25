"""The network: a small picture backbone and a head that remembers where things are."""

from __future__ import annotations

import timm
import torch
from torch import nn

from .data import TARGETS
from .geometry import FRAME

MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)
OUTPUTS = TARGETS + ("lens_spread", "shape_spread")


class Reader(nn.Module):
    """Takes RGB pictures in 0..1 at the squeezed frame. Returns one row of `OUTPUTS` each.

    The head keeps the grid of positions instead of averaging it away: where a line or a lamp sits in
    the frame is most of the evidence.
    """

    def __init__(self, backbone="mobilenetv4_conv_medium.e500_r256_in1k", width=96, hidden=192,
                 pretrained=True):
        super().__init__()
        self.settings = dict(backbone=backbone, width=width, hidden=hidden)
        self.eyes = timm.create_model(backbone, pretrained=pretrained, num_classes=0, global_pool="")
        self.eyes.conv_head = self.eyes.norm_head = nn.Identity()  # A million numbers that only name objects.
        with torch.no_grad():
            grid = self.eyes.eval().forward_features(torch.zeros(1, 3, FRAME[1], FRAME[0]))
        channels, rows, columns = grid.shape[1:]
        self.head = nn.Sequential(
            nn.Conv2d(channels, width, 1, bias=False), nn.BatchNorm2d(width), nn.Hardswish(),
            nn.Flatten(), nn.Dropout(0.25), nn.Linear(width * rows * columns, hidden), nn.Hardswish(),
            nn.Dropout(0.15), nn.Linear(hidden, len(OUTPUTS)))
        nn.init.zeros_(self.head[-1].weight)
        nn.init.zeros_(self.head[-1].bias)
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1))

    def forward(self, pictures):
        out = self.head(self.eyes.forward_features((pictures - self.mean) / self.std))
        spreads = out[:, 5:].clamp(-5, 1).exp()
        return torch.cat([out[:, :5], spreads], 1)


def unlikely(answer, spread, truth):
    """How badly a stated spread fits: the Laplace likelihood, turned around. Small only for an answer that is
    close to the truth and says so."""
    return (answer - truth).abs() / spread + spread.log()


def mean_known(each, known):
    return (each * known).sum() / known.sum().clamp(min=1)


def loss(out, values, known, taught=None):
    """How wrong a batch of answers is, in one number and for each kind of answer.

    `taught` holds the shape that a teacher saw, or NaN where it was not asked. There the answer follows the
    teacher, whose word is less random than one single truth. The spread still follows the truth, or it would
    only say how well the teacher is copied.
    """
    shape, spread = out[:, 1], out[:, 6]
    told = torch.zeros_like(shape, dtype=torch.bool) if taught is None else taught.isfinite()
    room = nn.functional.binary_cross_entropy_with_logits(out[:, 4], values[:, 4], reduction="none")
    parts = dict(lens=mean_known(unlikely(out[:, 0], out[:, 5], values[:, 0]), known[:, 0]),
                 shape=mean_known(unlikely(torch.where(told, shape.detach(), shape), spread, values[:, 1]), known[:, 1]),
                 pitch=mean_known((out[:, 2] - values[:, 2]).abs(), known[:, 2]),
                 roll=mean_known((out[:, 3] - values[:, 3]).abs(), known[:, 3]),
                 room=mean_known(room, known[:, 4]))
    total = parts["lens"] + parts["shape"] + 0.3 * (parts["pitch"] + parts["roll"] + parts["room"])
    if told.any():
        size = spread[told].detach()
        parts["taught"] = nn.functional.huber_loss(shape[told] / size, taught[told] / size, reduction="sum") / len(out)
        total = total + parts["taught"]
    return total, {name: float(part.detach()) for name, part in parts.items()}

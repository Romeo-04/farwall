"""Lens and view geometry. The only place in the Python code where these formulas live.

A photo is described by how far it reaches from its centre, as the tangent of the half angle across
and up-down. Both the lens and the photo's true shape follow from those two numbers. The size and
shape of the file play no part, which is why stretching a file cannot change them.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

FILM_DIAGONAL_MM = math.hypot(36, 24)
NORMAL_LENS_MM = 26.0  # A phone's main camera: the yardstick for "deeper than it looks".
FRAME = (288, 224)  # Every photo is squeezed to this width and height before the model sees it.


@dataclass(frozen=True)
class View:
    """What a photo shows, as tangents of the half angles across and up-down."""

    tan_x: float
    tan_y: float

    @classmethod
    def from_lens(cls, lens_mm: float, shape: float) -> View:
        """The view of a lens on a photo whose width divided by height is `shape`."""
        reach = FILM_DIAGONAL_MM / (2 * lens_mm)
        tan_y = reach / math.hypot(shape, 1)
        return cls(shape * tan_y, tan_y)

    @property
    def lens_mm(self) -> float:
        return FILM_DIAGONAL_MM / (2 * math.hypot(self.tan_x, self.tan_y))

    @property
    def true_shape(self) -> float:
        return self.tan_x / self.tan_y

    @property
    def across_deg(self) -> float:
        return 2 * math.degrees(math.atan(self.tan_x))

    @property
    def updown_deg(self) -> float:
        return 2 * math.degrees(math.atan(self.tan_y))

    @property
    def diagonal_deg(self) -> float:
        return 2 * math.degrees(math.atan(math.hypot(self.tan_x, self.tan_y)))


def stretch(file_shape: float, true_shape: float) -> float:
    """1.0 for an untouched photo, 1.2 for one made 20% wider."""
    return file_shape / true_shape


def depth_factor(lens_mm: float) -> float:
    """How many times deeper the room looks than in a photo from a phone's main camera."""
    return NORMAL_LENS_MM / lens_mm


def _rays(view: View, yaw: float, pitch: float, roll: float, size: tuple[int, int]) -> np.ndarray:
    """One unit ray per pixel. x points right, y down, z ahead. Positive pitch looks up."""
    width, height = size
    u = (np.arange(width, dtype=np.float32) + 0.5) / width * 2 - 1
    v = (np.arange(height, dtype=np.float32) + 0.5) / height * 2 - 1
    x, y = np.meshgrid(u * view.tan_x, v * view.tan_y)
    rays = np.stack([x, y, np.ones_like(x)], -1)
    rays /= np.linalg.norm(rays, axis=-1, keepdims=True)
    return rays @ rotation(yaw, pitch, roll).T.astype(np.float32)


def rotation(yaw: float, pitch: float, roll: float) -> np.ndarray:
    """Turn right by yaw, look up by pitch, lean clockwise by roll. Degrees."""
    a, p, r = (math.radians(d) for d in (yaw, pitch, roll))
    turn = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])
    tilt = np.array([[1, 0, 0], [0, math.cos(p), -math.sin(p)], [0, math.sin(p), math.cos(p)]])
    lean = np.array([[math.cos(r), -math.sin(r), 0], [math.sin(r), math.cos(r), 0], [0, 0, 1]])
    return turn @ tilt @ lean


def look(panorama: np.ndarray, view: View, yaw=0.0, pitch=0.0, roll=0.0, size=FRAME) -> np.ndarray:
    """The picture a camera with this view would take inside a 360 degree photo."""
    rays = _rays(view, yaw, pitch, roll, size)
    height, width = panorama.shape[:2]
    lon = np.arctan2(rays[..., 0], rays[..., 2])
    lat = np.arcsin(np.clip(rays[..., 1], -1, 1))
    columns = (lon / (2 * math.pi) + 0.5) * width - 0.5
    rows = (lat / math.pi + 0.5) * height - 0.5
    return cv2.remap(panorama, columns.astype(np.float32), rows.astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def reframe(photo: np.ndarray, taken: View, wanted: View, yaw=0.0, pitch=0.0, roll=0.0,
            size=FRAME) -> np.ndarray | None:
    """The picture another lens would take from the same spot, or None if it leaves the photo."""
    rays = _rays(wanted, yaw, pitch, roll, size)
    if rays[..., 2].min() <= 0.05:
        return None
    u = rays[..., 0] / rays[..., 2] / taken.tan_x
    v = rays[..., 1] / rays[..., 2] / taken.tan_y
    if max(np.abs(u).max(), np.abs(v).max()) > 1:
        return None
    height, width = photo.shape[:2]
    columns = (u + 1) / 2 * width - 0.5
    rows = (v + 1) / 2 * height - 0.5
    return cv2.remap(photo, columns.astype(np.float32), rows.astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def squeeze(photo: np.ndarray, size=FRAME) -> np.ndarray:
    """Fit the whole photo into the model's frame and forget its own shape."""
    shrinking = photo.shape[1] >= size[0] and photo.shape[0] >= size[1]
    return cv2.resize(photo, size, interpolation=cv2.INTER_AREA if shrinking else cv2.INTER_LINEAR)

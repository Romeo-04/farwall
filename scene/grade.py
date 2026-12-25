"""One curve from light to screen colour, used for every texture and test picture. numpy only."""

import numpy as np

SHOULDER = 0.62  # Below this the paint keeps its exact web colour. Above it, light rolls off softly.


def screen(light, exposure=1.0):
    """Linear light, height x width x 3, to screen colour 0..1.

    Each channel rolls off on its own, which turns sunlit marigold toward yellow the way film does.
    Half of that shift is taken back so the wall keeps its name.
    """
    x = np.maximum(np.asarray(light, np.float32)[..., :3], 0) * exposure
    apart = _roll(x)
    peak = np.maximum(x.max(-1, keepdims=True), 1e-6)
    together = x / peak * _roll(peak)
    x = 0.55 * apart + 0.45 * together
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - 0.055).clip(0, 1)


def _roll(x):
    room = 1 - SHOULDER
    return np.where(x < SHOULDER, x, SHOULDER + room * (1 - np.exp(-(x - SHOULDER) / room)))

"""The lens a camera wrote into its own file, as a 35 mm-equivalent focal length.

Only the lens, the camera model, the software name and the size are read. The place, the owner and
serial numbers stay in the file.
"""

from __future__ import annotations

import io
import math

from PIL import Image

from .geometry import FILM_DIAGONAL_MM

TAGS = {
    "FocalLength": 0x920A, "FocalLengthIn35mmFilm": 0xA405, "PixelXDimension": 0xA002,
    "PixelYDimension": 0xA003, "FocalPlaneXResolution": 0xA20E, "FocalPlaneResolutionUnit": 0xA210,
    "DigitalZoomRatio": 0xA404,
}
UNIT_MM = {2: 25.4, 3: 10.0, 4: 1.0, 5: 0.001}

# Canon's EOS cameras do not write the 35 mm value. Their sensors come in three sizes.
CANON_FULL_FRAME = ("EOS 5D", "EOS 6D", "EOS-1DS", "EOS-1D X", "EOS R", "EOS RP")
CANON_FULL_FRAME_NOT = ("EOS R7", "EOS R10", "EOS R50", "EOS R100")


def sensor_diagonal(fields: dict) -> float | None:
    model = fields.get("Model", "").upper()
    if "EOS" in model and "EOS M" not in model:
        if any(name in model for name in CANON_FULL_FRAME) and not any(n in model for n in CANON_FULL_FRAME_NOT):
            return FILM_DIAGONAL_MM
        return FILM_DIAGONAL_MM / (1.3 if "EOS-1D" in model else 1.62)
    density, unit = fields.get("FocalPlaneXResolution"), UNIT_MM.get(fields.get("FocalPlaneResolutionUnit"))
    across, updown = fields.get("PixelXDimension"), fields.get("PixelYDimension")
    if not (density and unit and across and updown):
        return None
    width = max(across, updown) / density * unit
    diagonal = width * math.hypot(1, min(across, updown) / max(across, updown))
    return diagonal if 5.5 <= diagonal <= 45 else None


def lens_from_fields(fields: dict) -> float | None:
    written = fields.get("FocalLengthIn35mmFilm") or 0
    if 6 <= written <= 1200:
        return float(written)
    focal, diagonal = fields.get("FocalLength") or 0, sensor_diagonal(fields)
    if focal <= 0 or diagonal is None:
        return None
    return focal * FILM_DIAGONAL_MM / diagonal


def number(value) -> float:
    try:
        value = float(value)
        return value if math.isfinite(value) else 0.0
    except (TypeError, ValueError, ZeroDivisionError):
        return 0.0


def read(start_of_file: bytes) -> dict | None:
    """Read the note from the first bytes of a photo. Returns None when they are not a photo."""
    try:
        photo = Image.open(io.BytesIO(start_of_file))
        exif = photo.getexif()
        inside = exif.get_ifd(0x8769)
    except (OSError, SyntaxError, ValueError, TypeError, KeyError):
        return None
    fields = {name: number(inside.get(tag)) for name, tag in TAGS.items() if inside.get(tag) is not None}
    fields["Model"] = str(exif.get(0x0110, "")).strip("\0 ")
    return dict(lens_mm=lens_from_fields(fields), focal_mm=fields.get("FocalLength") or None,
                camera=fields["Model"], software=str(exif.get(0x0131, "")).strip("\0 ")[:60],
                zoom=fields.get("DigitalZoomRatio") or 1.0, width=photo.size[0], height=photo.size[1])

"""The exported model, ready for `reading.read`. Needs no torch, and works like the browser does.

    ask = served.open_model(served.CONTRACT / "farwall.onnx")
    reading.read(ask, [photo])
"""

from __future__ import annotations

import pathlib

import numpy as np
import onnxruntime

CONTRACT = pathlib.Path(__file__).parents[2] / "contract"


def open_model(file: pathlib.Path | bytes, threads: int = 0):
    """Takes squeezed pictures as OpenCV holds them and returns one row of numbers for each."""
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    session = onnxruntime.InferenceSession(file if isinstance(file, bytes) else str(file), options,
                                           providers=["CPUExecutionProvider"])

    def ask(pictures: np.ndarray) -> np.ndarray:
        return session.run(None, {"pictures": pictures[..., ::-1].astype(np.float32) / 255})[0]

    return ask

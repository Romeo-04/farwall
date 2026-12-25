"""Turn a trained model into the one file the browser loads, and describe it.

    python -m farwall.export --data data --run runs/06

Writes three files to `contract/`: the model, its description, and examples with the right answers.
The ranges are fitted here, on the validation photos and with the exported file itself.
"""

from __future__ import annotations

import argparse
import base64
import dataclasses
import hashlib
import io
import json
import pathlib

import cv2
import numpy as np
import onnx
import torch
from onnx import helper, numpy_helper
from torch import nn

from . import data, exam, geometry as g, metrics, reading, served, sources
from .model import OUTPUTS, Reader
from .train import answers

SHARE = 0.8  # A stated range should hold the truth this often.
ROOMS_KEPT = 0.95  # The share of real rooms that must not be called "not a room".
FALSE_ALARMS = 0.05  # The share of untouched photos that may be called stretched, and the same for squeezed.


class SideBySide(nn.Module):
    """Takes pictures the way a web page holds them: red, green and blue of each spot side by side."""

    def __init__(self, reader):
        super().__init__()
        self.reader = reader

    def forward(self, pictures):
        return self.reader(pictures.permute(0, 3, 1, 2))


def to_onnx(reader: Reader) -> bytes:
    """The model as one file for ONNX Runtime. It takes any number of pictures at once."""
    file = io.BytesIO()
    example = torch.zeros(2, g.FRAME[1], g.FRAME[0], 3)
    torch.onnx.export(SideBySide(reader).eval(), (example,), file, dynamo=False, opset_version=17,
                      input_names=["pictures"], output_names=["rows"],
                      dynamic_axes=dict(pictures={0: "count"}, rows={0: "count"}))
    model = onnx.load_from_string(file.getvalue())
    halve(model.graph)
    onnx.checker.check_model(model)
    return model.SerializeToString()


def halve(graph: onnx.GraphProto):
    """Store the learned numbers in 16 bits. A step in front of each use turns them back to 32."""
    back = []
    for table in graph.initializer:
        values = numpy_helper.to_array(table)
        if values.dtype == np.float32 and values.size >= 32:
            name = table.name
            table.CopyFrom(numpy_helper.from_array(values.astype(np.float16), name + ".16"))
            back.append(helper.make_node("Cast", [name + ".16"], [name], to=onnx.TensorProto.FLOAT))
    steps = back + list(graph.node)
    del graph.node[:]
    graph.node.extend(steps)


def fit(ask, root, lists) -> dict:
    """The lean of the shape, how wide the ranges must be, and how sure a verdict must be. Validation photos only.

    A verdict looks at log(stretch) divided by the spread the model gave for that photo.
    """
    _, (lens, lens_spread), (off, shape_spread), _, lean = exam.Validation(root, lists).errors(ask)
    looks = exam.look_at_all(ask, (exam.photo_of(root, r) for r in lists["val"] + lists["plain_val"]))
    rooms = [a.room for a in exam.answers(looks)]
    untouched = off[1.0] / shape_spread[:len(off[1.0])]
    return dict(lean=lean,
                range=dict(share=SHARE, lens=metrics.range_factor(lens, lens_spread, SHARE),
                           shape=metrics.range_factor(np.concatenate(list(off.values())), shape_spread, SHARE)),
                verdict=dict(false_alarms=FALSE_ALARMS, wider=float(np.quantile(untouched, 1 - FALSE_ALARMS)),
                             narrower=float(np.quantile(untouched, FALSE_ALARMS))),
                room_at_least=float(np.quantile(rooms, 1 - ROOMS_KEPT)))


def examples(ask, root, lists, about) -> dict:
    """Small views into CC0 rooms by Poly Haven, as raw colours, with the answer each must give.

    The same answer is then read for a file that is as it should be, one far too wide and one far too narrow.
    """
    cases = []
    views = (("wide", 13.5, 4 / 3, 118, -4), ("normal", 27, 3 / 2, 40, 2), ("upright", 18, 3 / 4, 250, -8))
    rooms = [p for p in lists["rounds_val"] if p.parent.parent.name == "polyhaven"]
    for path, (name, lens, shape, yaw, pitch) in zip(rooms, views):
        size = (160, round(160 / shape)) if shape >= 1 else (round(160 * shape), 160)
        picture = g.look(data.load(path), g.View.from_lens(lens, shape), yaw=yaw, pitch=pitch, size=size)
        rgba = cv2.cvtColor(picture, cv2.COLOR_BGR2RGBA)
        answer = reading.read(ask, [picture])[0]
        files = [answer.true_shape * stretch for stretch in (1.0, 1.7, 0.6)]
        cases.append(dict(name=f"{name}, {path.stem}", width=size[0], height=size[1],
                          rgba=base64.b64encode(rgba.tobytes()).decode(), answer=vars(answer),
                          readings=[dict(file_shape=f, **dataclasses.asdict(reading.settle(answer, f, about))) for f in files]))
    note = ("Views into 360 degree rooms from polyhaven.com (CC0). `answer` is what the exported model says in Python, "
            "`readings` what the page must make of it for files of three shapes.")
    return dict(about=note, cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=pathlib.Path, required=True)
    parser.add_argument("--run", type=pathlib.Path, required=True)
    args = parser.parse_args()

    kept = torch.load(args.run / "best.pt", map_location="cpu", weights_only=True)
    reader = Reader(**kept["settings"], pretrained=False)
    reader.load_state_dict(kept["weights"])
    file = to_onnx(reader)
    ask, lists = served.open_model(file), sources.gather(args.data)
    photos = np.stack([g.squeeze(exam.photo_of(args.data, r)) for r in lists["val"]])
    print("largest change from the trained model:", np.abs(ask(photos) - answers(reader.eval(), "cpu")(photos)).max(0).round(4))

    about = dict(file="farwall.onnx", bytes=len(file), sha256=hashlib.sha256(file).hexdigest(),
                 frame=g.FRAME, outputs=OUTPUTS, lens_centre_mm=round(float(np.exp(data.LENS_CENTRE)), 6),
                 **fit(ask, args.data, lists), made_from=dict(run=args.run.name, step=kept["step"], **kept["settings"]))
    (served.CONTRACT / about["file"]).write_bytes(file)
    for name, content in (("model.json", about), ("reading-cases.json", examples(ask, args.data, lists, about))):
        (served.CONTRACT / name).write_text(json.dumps(content, indent=1) + "\n", encoding="utf8", newline="\n")
    print(json.dumps(about, indent=1))


if __name__ == "__main__":
    main()

"""Say how likely each photo shows a room, with the public Places365 scene classifier (ResNet-18).

    python label_rooms.py ml/data/places ml/data/commons ml/data/openimages

Writes `rooms.json` next to each `rows.jsonl`: {photo id: [room, indoors]}, both 0 to 1. It decides
which photos teach "this is a room" and which photos the exam uses. Test photos are checked by eye too.
"""

import json
import pathlib
import sys

import cv2
import numpy as np
import torch
import torchvision

ROOMS = {
    "bedroom", "bedchamber", "hotel_room", "living_room", "dining_room", "kitchen", "bathroom", "home_office",
    "office", "childs_room", "nursery", "dorm_room", "youth_hostel", "attic", "basement", "television_room",
    "recreation_room", "playroom", "waiting_room", "conference_room", "hospital_room", "dressing_room", "closet",
    "utility_room", "berth", "home_theater", "computer_room", "reception", "classroom", "artists_loft", "parlor",
}
MEAN, STD = np.array([0.485, 0.456, 0.406], np.float32), np.array([0.229, 0.224, 0.225], np.float32)


def load_model(folder):
    kept = torch.load(folder / "resnet18_places365.pth.tar", map_location="cpu", weights_only=True)
    model = torchvision.models.resnet18(num_classes=365)
    model.load_state_dict({name.removeprefix("module."): value for name, value in kept["state_dict"].items()})
    names = [line.split()[0].split("/", 2)[2] for line in (folder / "categories_places365.txt").open()]
    indoors = np.array([line.split()[1] == "1" for line in (folder / "IO_places365.txt").open()])
    return model.eval(), np.array([name in ROOMS for name in names]), indoors


def picture(path):
    photo = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    small = cv2.resize(photo, (256, 224), interpolation=cv2.INTER_AREA)[..., ::-1].astype(np.float32) / 255
    return torch.from_numpy(((small - MEAN) / STD).transpose(2, 0, 1).copy())


@torch.no_grad()
def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, rooms, indoors = load_model(pathlib.Path(sys.argv[1]))
    model = model.to(device)
    for folder in map(pathlib.Path, sys.argv[2:]):
        target = folder / "rooms.json"
        known = json.loads(target.read_text()) if target.exists() else {}
        ids = [str(json.loads(line)["id"]) for line in (folder / "rows.jsonl").open(encoding="utf8")]
        todo = [i for i in ids if i not in known and (folder / "img" / f"{i}.jpg").exists()]
        for start in range(0, len(todo), 64):
            part = todo[start:start + 64]
            batch = torch.stack([picture(folder / "img" / f"{i}.jpg") for i in part]).to(device)
            chance = (model(batch).softmax(1) + model(batch.flip(3)).softmax(1)).cpu().numpy() / 2
            for photo_id, row in zip(part, chance):
                known[photo_id] = [round(float(row[rooms].sum()), 3), round(float(row[indoors].sum()), 3)]
        target.write_text(json.dumps(known))
        room = np.array([v[0] for v in known.values()])
        print(f"{folder.name}: {len(known)} photos, {(room > 0.5).sum()} look like rooms, "
              f"{(room < 0.1).sum()} do not", flush=True)


if __name__ == "__main__":
    main()

"""Download openly licensed photos of rooms from Open Images (CC BY 2.0).

These files carry no lens data. They teach the model what an untouched room looks like, which is the
"true shape" half of the answer. With --not-rooms it downloads everything else, which teaches the model
to say "this is not a room".

    python fetch_open_images.py OUT_DIR --count          # only count the candidates
    python fetch_open_images.py OUT_DIR --limit 6000     # download, resumes where it stopped
    python fetch_open_images.py OUT_DIR --not-rooms --limit 2000
    python fetch_open_images.py OUT_DIR --more --limit 17000    # reads 3.6 GB of lists, keeps none of them
"""

import argparse
import collections
import concurrent.futures as cf
import csv
import io
import json
import pathlib
import urllib.request

import cv2
import numpy as np

BASE = "https://storage.googleapis.com/openimages/"
PHOTO = "https://open-images-dataset.s3.amazonaws.com/{split}/{id}.jpg"
AGENT = {"User-Agent": "research-client/1.0"}
LONG_SIDE = 512

# A photo qualifies when it carries one of these labels. In the small lists a person confirmed them.
ROOM_LABELS = {
    "Living room", "Bedroom", "Bathroom", "Dining room", "Room", "Interior design", "Suite",
    "Loft", "Real estate", "Hotel", "Kitchen", "Bed frame", "Nightstand", "Bathtub", "Home",
    "Bed sheet", "Hardwood", "Laminate flooring", "Wood flooring", "Window treatment",
}
SPLITS = {
    "validation": ("v7/oidv7-val-annotations-human-imagelabels.csv",
                   "2018_04/validation/validation-images-with-rotation.csv"),
    "test": ("v7/oidv7-test-annotations-human-imagelabels.csv",
             "2018_04/test/test-images-with-rotation.csv"),
}
MORE = {"train": ("2017_11/train/annotations-machine.csv", "2018_04/train/train-images-boxable-with-rotation.csv")}
SURE = tuple(f",{c / 10}" for c in range(7, 11))  # How sure the labelling machine must be: 0.7 and up.
# The big list has room to be choosy: a whole room, not one object, and few photos per person.
WHOLE_ROOM = {"Living room", "Bedroom", "Bathroom", "Dining room", "Room", "Interior design", "Suite", "Hotel", "Kitchen"}
PER_PERSON = 8


def stream_csv(path, only_ending=None):
    """Read a list line by line, without storing it. `only_ending` skips the other lines early."""
    request = urllib.request.Request(BASE + path, headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as response:
        text = io.TextIOWrapper(io.BufferedReader(response, 1 << 20), encoding="utf-8", newline="")
        yield next(csv.reader([text.readline()]))
        yield from csv.reader(line for line in text if not only_ending or line.rstrip().endswith(only_ending))


def find_candidates(not_rooms=False, splits=SPLITS, sure=(",1", ",1.0")):
    names = {row[0]: row[1] for row in stream_csv("v7/oidv7-class-descriptions.csv")}
    wanted = {mid: name for mid, name in names.items() if name in ROOM_LABELS}
    missing = ROOM_LABELS - set(wanted.values())
    if missing:
        print("labels not in Open Images:", sorted(missing))
    found = {}
    for split, (labels, images) in splits.items():
        confirmed = collections.defaultdict(set)
        rows = stream_csv(labels, only_ending=sure)
        head = next(rows)
        at = {name: head.index(name) for name in ("ImageID", "LabelName", "Confidence")}
        for row in rows:
            if row[at["LabelName"]] in wanted:
                confirmed[row[at["ImageID"]]].add(wanted[row[at["LabelName"]]])
        rows = stream_csv(images)
        head = next(rows)
        at = {name: head.index(name) for name in
              ("ImageID", "OriginalLandingURL", "License", "Author", "Title", "Rotation")}
        for row in rows:
            image_id = row[at["ImageID"]]
            if (image_id in confirmed) != not_rooms and row[at["Rotation"]] in ("", "0", "0.0"):
                found[image_id] = {
                    "id": image_id, "split": split, "labels": sorted(confirmed.get(image_id, ())),
                    "page": row[at["OriginalLandingURL"]], "license": row[at["License"]],
                    "author": row[at["Author"]], "title": row[at["Title"]],
                } | ({"other": True} if not_rooms else {})
    return found


def choosy(found):
    """At least two room labels, one of them a whole room, and at most a few photos per person."""
    per_person, kept = collections.Counter(), {}
    for image_id, row in sorted(found.items(), key=lambda item: (-len(item[1]["labels"]), item[0])):
        if len(row["labels"]) < 2 or not WHOLE_ROOM & set(row["labels"]) or per_person[row["author"]] >= PER_PERSON:
            continue
        per_person[row["author"]] += 1
        kept[image_id] = row
    return kept


def download(row, folder):
    target = folder / f"{row['id']}.jpg"
    if target.exists():
        return row
    request = urllib.request.Request(PHOTO.format(**row), headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as response:
        image = cv2.imdecode(np.frombuffer(response.read(), np.uint8), cv2.IMREAD_COLOR)
    if image is None or min(image.shape[:2]) < 300:
        return None
    height, width = image.shape[:2]
    scale = LONG_SIDE / max(height, width)
    small = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(target), small, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return row | {"w": width, "h": height}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--count", action="store_true")
    parser.add_argument("--not-rooms", action="store_true", help="photos where nobody confirmed a room label")
    parser.add_argument("--more", action="store_true", help="look through the big training list as well")
    parser.add_argument("--limit", type=int, default=6000)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    found = choosy(find_candidates(splits=MORE, sure=SURE)) if args.more else find_candidates(args.not_rooms)
    tally = collections.Counter(label for row in found.values() for label in row["labels"])
    print(len(found), "candidates", dict(tally.most_common()))
    if args.count:
        return

    folder = args.out / "img"
    folder.mkdir(parents=True, exist_ok=True)
    index = args.out / "rows.jsonl"
    done = {json.loads(line)["id"] for line in index.open(encoding="utf8")} if index.exists() else set()
    # More room labels first: those photos show a room, not one object in it.
    todo = sorted((r for r in found.values() if r["id"] not in done), key=lambda r: (-len(r["labels"]), r["id"]))
    todo = todo[: max(0, args.limit - len(done))]
    kept = 0
    with cf.ThreadPoolExecutor(args.workers) as pool, index.open("a", encoding="utf8") as out:
        jobs = [pool.submit(download, row, folder) for row in todo]
        for count, job in enumerate(cf.as_completed(jobs), 1):
            try:
                row = job.result()
            except OSError as error:
                print("skipped:", error)
                continue
            if row:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                kept += 1
            if count % 500 == 0:
                out.flush()
                print(f"{count}/{len(todo)} fetched, {kept} kept", flush=True)
    print("DONE", kept)


if __name__ == "__main__":
    main()

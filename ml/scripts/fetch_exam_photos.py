"""Download larger copies of the validation and test photos, the size people really have.

The training photos are about 500 pixels wide. At that size traces of the original pixels survive in
the model's frame, and they tell a photo's true shape without any look at the room. In a photo of
1,000 pixels or more they are averaged away, so every exam uses these larger copies.

It also notes the author, licence and page of all Wikimedia photos. Resumes where it stopped.

    python scripts/fetch_exam_photos.py data
"""

import argparse
import concurrent.futures as cf
import json
import pathlib
import sys
import urllib.parse
import urllib.request

sys.path[:0] = [str(pathlib.Path(__file__).parents[1]), str(pathlib.Path(__file__).parent)]
from farwall import data, sources  # noqa: E402
from fetch_commons_photos import AGENT, API, Client, credits  # noqa: E402
from fetch_open_images import PHOTO  # noqa: E402

WIDTH = 1280  # One of the widths that Wikimedia keeps ready.


def save(target, received) -> bool:
    if received[:2] != b"\xff\xd8":
        return False
    target.write_bytes(received)
    return True


def open_images(root, rows):
    folder = root / "openimages" / "large"
    folder.mkdir(parents=True, exist_ok=True)
    todo = [r for r in rows if not (folder / f"{r['id']}.jpg").exists()]

    def fetch(row):
        request = urllib.request.Request(PHOTO.format(**row), headers=AGENT)
        with urllib.request.urlopen(request, timeout=60) as response:
            return save(folder / f"{row['id']}.jpg", response.read())

    with cf.ThreadPoolExecutor(4) as pool:
        done = sum(pool.map(fetch, todo))
    print(f"Open Images: {done} of {len(todo)} fetched, {len(rows)} in all", flush=True)


def pages(client, ids):
    """What Wikimedia says about these photos, 50 at a time."""
    for start in range(0, len(ids), 50):
        query = dict(action="query", pageids="|".join(map(str, ids[start:start + 50])), prop="imageinfo",
                     iiprop="url|size|extmetadata", iiextmetadatafilter="Artist|LicenseShortName", iiurlwidth=WIDTH,
                     format="json", formatversion=2, maxlag=5)
        for page in json.loads(client.get(API + "?" + urllib.parse.urlencode(query)))["query"]["pages"]:
            if page.get("imageinfo"):
                yield page, page["imageinfo"][0]
            else:
                print("gone:", page.get("pageid"), flush=True)
        print(f"Wikimedia: {min(start + 50, len(ids))} of {len(ids)}", flush=True)


def commons(root, exam):
    """Larger copies of the exam photos, and the author and licence of every photo."""
    folder, notes = root / "commons" / "large", root / "commons" / "credits.jsonl"
    folder.mkdir(parents=True, exist_ok=True)
    noted = {r["id"] for r in data.read_rows(notes)}
    larger = {r["id"] for r in exam if not (folder / f"{r['id']}.jpg").exists()}
    client = Client()
    with notes.open("a", encoding="utf8") as out:
        for page, info in pages(client, sorted(larger | {r["id"] for r in data.read_rows(root / "commons" / "rows.jsonl")} - noted)):
            number = page["pageid"]
            if number in larger and not save(folder / f"{number}.jpg", client.get(info["thumburl"])):
                continue
            if number not in noted:
                out.write(json.dumps(dict(id=number, title=page["title"], **credits(info)), ensure_ascii=False) + "\n")
                out.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("data", type=pathlib.Path)
    root = parser.parse_args().data
    lists = sources.gather(root)
    open_images(root, lists["plain_val"] + lists["plain_test"])
    commons(root, lists["val"] + lists["test"] + lists["val_other"] + lists["test_other"])
    print("DONE")


if __name__ == "__main__":
    main()

"""Download larger copies of the validation and test photos, the size people really have.

The training photos are about 500 pixels wide. At that size traces of the original pixels survive in
the model's frame, and they tell a photo's true shape without any look at the room. In a photo of
1,000 pixels or more they are averaged away, so every exam uses these larger copies.

It also notes the author, licence and page of the Wikimedia photos. Resumes where it stopped.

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
from farwall import sources  # noqa: E402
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


def commons(root, rows):
    folder, notes = root / "commons" / "large", root / "commons" / "credits.jsonl"
    folder.mkdir(parents=True, exist_ok=True)
    noted = {json.loads(line)["id"] for line in notes.open(encoding="utf8")} if notes.exists() else set()
    todo = [r["id"] for r in rows if not (folder / f"{r['id']}.jpg").exists() or r["id"] not in noted]
    client, done = Client(), 0
    with notes.open("a", encoding="utf8") as out:
        for start in range(0, len(todo), 50):
            query = dict(action="query", pageids="|".join(map(str, todo[start:start + 50])), prop="imageinfo",
                         iiprop="url|size|extmetadata", iiextmetadatafilter="Artist|LicenseShortName", iiurlwidth=WIDTH,
                         format="json", formatversion=2, maxlag=5)
            for page in json.loads(client.get(API + "?" + urllib.parse.urlencode(query)))["query"]["pages"]:
                info = (page.get("imageinfo") or [None])[0]
                if not info:
                    print("gone:", page.get("pageid"), flush=True)
                    continue
                if save(folder / f"{page['pageid']}.jpg", client.get(info["thumburl"])):
                    out.write(json.dumps(dict(id=page["pageid"], title=page["title"], **credits(info)), ensure_ascii=False) + "\n")
                    out.flush()
                    done += 1
            print(f"Wikimedia: {done} of {len(todo)}", flush=True)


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

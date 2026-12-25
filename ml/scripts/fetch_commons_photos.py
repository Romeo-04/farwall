"""Download real interior photos whose camera noted the lens, from Wikimedia Commons.

One connection, a pause between requests, and `Retry-After` respected. Wide lenses first, because
those are rare. Resumes where it stopped.

    python fetch_commons_photos.py ml/data/commons --scan 700 --total 9000
"""

import argparse
import collections
import hashlib
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from farwall import lensnote  # noqa: E402

API = "https://commons.wikimedia.org/w/api.php"
AGENT = {"User-Agent": "research-client/1.0"}
PLACES = ["Hotel rooms", "Bedrooms", "Living rooms", "Kitchens", "Dining rooms", "Bathrooms",
          "Interiors of houses", "Interiors of hotels", "Interiors of apartments", "Lounges",
          "Offices", "Dormitories", "Meeting rooms", "Classrooms", "Interiors of restaurants",
          "Interiors of libraries", "Interiors of palaces", "Interiors of castles", "Studies (rooms)"]
SORTS = ["create_timestamp_desc", "create_timestamp_asc", "last_edit_desc", "relevance"]
STITCHED = re.compile(r"panoram|\b360\b|fish.?eye|pano\b|hugin|ptgui|autostitch|photosynth", re.I)
CAMERA_SHAPES = (3 / 2, 4 / 3, 16 / 9)
MOST_PER_PERSON = 14


class Client:
    def __init__(self, gap=1.6):
        self.gap, self.last, self.slowed = gap, 0.0, 0

    def get(self, url, tries=6):
        for attempt in range(tries):
            time.sleep(max(0.0, self.last + self.gap - time.time()))
            self.last = time.time()
            try:
                return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=40).read()
            except urllib.error.HTTPError as error:
                if error.code not in (429, 503):
                    raise
                self.slowed += 1
                self.gap = min(4.0, self.gap * 1.1)
                time.sleep(max(float(error.headers.get("Retry-After") or 0), 8 * (attempt + 1)))
            except OSError:
                time.sleep(3 * (attempt + 1))
        raise OSError("gave up")


def number(value):
    if isinstance(value, str) and "/" in value:
        top, _, bottom = value.partition("/")
        value = lensnote.number(top) / (lensnote.number(bottom) or 1)
    return lensnote.number(value)


def credits(info):
    """Who took a photo, under which licence, and the page that says so."""
    extra = info.get("extmetadata") or {}
    artist = re.sub(r"<[^>]+>|\s+", " ", html.unescape((extra.get("Artist") or {}).get("value") or "")).strip()
    return dict(author=artist, license=(extra.get("LicenseShortName") or {}).get("value") or "",
                page=info.get("descriptionurl") or "")


def shape_of(a, b):
    return max(a, b) / min(a, b)


def as_candidate(page, place):
    info = (page.get("imageinfo") or [{}])[0]
    noted = {x["name"]: x["value"] for x in (info.get("metadata") or []) if isinstance(x, dict)}
    fields = {name: number(noted[name]) for name in lensnote.TAGS if name in noted}
    fields["Model"] = str(noted.get("Model") or "")
    lens = lensnote.lens_from_fields(fields)
    width, height = info.get("width") or 0, info.get("height") or 0
    if lens is None or not 9 <= lens <= 60 or min(width, height) < 900 or "thumburl" not in info:
        return None
    if min(abs(shape_of(width, height) - s) for s in CAMERA_SHAPES) > 0.012:
        return None  # Cut after it was taken, so the noted lens no longer fits.
    noted_w, noted_h = fields.get("PixelXDimension"), fields.get("PixelYDimension")
    if noted_w and noted_h and abs(shape_of(noted_w, noted_h) - shape_of(width, height)) > 0.02:
        return None
    if (fields.get("DigitalZoomRatio") or 1) > 1.05:
        return None
    if STITCHED.search(" ".join([page["title"], str(noted.get("Software") or ""), str(noted.get("LensModel") or "")])):
        return None
    credit = credits(info)
    person = credit["author"].lower() or info.get("user") or ""
    return dict(id=page["pageid"], title=page["title"], tree=place, f35=round(lens, 2), f=fields.get("FocalLength", 0),
                w=width, h=height, url=info["thumburl"], grp=hashlib.sha1(person.encode()).hexdigest()[:12],
                cam=fields["Model"][:40], sw=str(noted.get("Software") or "")[:40], zoom=fields.get("DigitalZoomRatio", 0),
                **credit)


def scan(client, seconds, have):
    found, page_of, finished, started = {}, collections.Counter(), set(), time.time()
    turn = 0
    while time.time() - started < seconds and len(finished) < len(PLACES) * len(SORTS):
        place, sort = PLACES[turn % len(PLACES)], SORTS[(turn // len(PLACES)) % len(SORTS)]
        turn += 1
        key = place, sort
        if key in finished:
            continue
        query = dict(action="query", generator="search", gsrsearch=f'deepcat:"{place}" filemime:image/jpeg',
                     gsrnamespace=6, gsrlimit=50, gsroffset=50 * page_of[key], gsrsort=sort, prop="imageinfo",
                     iiprop="metadata|size|url|user|extmetadata", iiextmetadatafilter="Artist|LicenseShortName",
                     iiurlwidth=500, format="json", formatversion=2, maxlag=5)
        page_of[key] += 1
        try:
            pages = json.loads(client.get(API + "?" + urllib.parse.urlencode(query))).get("query", {}).get("pages", [])
        except (OSError, ValueError) as error:
            print(place, sort, "skipped:", error, flush=True)
            finished.add(key)
            continue
        if not pages:
            finished.add(key)
        for page in pages:
            if page["pageid"] not in have and page["pageid"] not in found:
                candidate = as_candidate(page, place)
                if candidate:
                    found[page["pageid"]] = candidate
        if turn % 40 == 0:
            wide = sum(c["f35"] <= 20 for c in found.values())
            print(f"scan {time.time() - started:.0f}s: {turn} pages, {len(found)} new photos with a lens, "
                  f"{wide} very wide", flush=True)
    return list(found.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--scan", type=float, default=700, help="seconds to look for photos")
    parser.add_argument("--total", type=float, default=9000, help="seconds in all")
    args = parser.parse_args()
    started, client = time.time(), Client()
    index, folder = args.out / "rows.jsonl", args.out / "img"
    folder.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(line) for line in index.open(encoding="utf8")] if index.exists() else []
    found = scan(client, args.scan, {r["id"] for r in rows})

    per_person = collections.Counter(r["grp"] for r in rows)
    rooms_first = {place: i for i, place in enumerate(PLACES)}
    found.sort(key=lambda r: ((0 if r["f35"] <= 20 else 1 if r["f35"] <= 25 else 2) + (rooms_first[r["tree"]] > 8),
                              hashlib.sha1(str(r["id"]).encode()).hexdigest()))
    kept = 0
    with index.open("a", encoding="utf8") as out:
        for count, row in enumerate(found, 1):
            if time.time() - started > args.total:
                break
            if per_person[row["grp"]] >= MOST_PER_PERSON:
                continue
            try:
                data = client.get(row["url"])
            except OSError:
                continue
            if data[:2] != b"\xff\xd8":
                continue
            (folder / f"{row['id']}.jpg").write_bytes(data)
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            per_person[row["grp"]] += 1
            kept += 1
            if kept % 100 == 0:
                print(f"{time.time() - started:.0f}s {kept} photos ({count}/{len(found)}), gap {client.gap:.1f}s, "
                      f"slowed {client.slowed} times", flush=True)
    print("DONE", kept, "photos", f"{time.time() - started:.0f}s")


if __name__ == "__main__":
    main()

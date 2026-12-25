"""Download 360 degree photos of interiors from Wikimedia Commons.

The list of panoramas, their authors and licences comes from the CommonsPano dataset (LiteCalib,
2026). This script fetches a 1920 px copy of each one from Commons, one request at a time.

    python fetch_panoramas.py ATTRIBUTION_CSV OUT_DIR --seconds 3600
"""

import argparse
import csv
import json
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
AGENT = {"User-Agent": "research-client/1.0"}
WIDTH = 1920

INDOORS = re.compile(
    r"interior|inside|indoor|\broom|bedroom|\bhall\b|kitchen|bathroom|living|apartment|\bflat\b|"
    r"hotel|lobby|office|library|museum|church|chapel|school|classroom|studio|suite|cabin|dining|"
    r"lounge|caf[eé]|restaurant|\bbar\b|\bshop\b|gallery|theat|corridor|stair|innen|zimmer|salle|"
    r"chambre|\bsala\b|intérieur|interno|wohn|küche|bibliot", re.I)
OUTDOORS = re.compile(
    r"exterior|outside|garden|street|road|square|courtyard|park\b|aerial|drone|vor de|in front of|"
    r"beach|yard|roof|außen|terrace|terrasse|cemetery|parking", re.I)


class PoliteClient:
    """One request at a time, with a gap, and a longer gap when the server asks for it."""

    def __init__(self, gap=1.6):
        self.gap, self.last = gap, 0.0

    def get(self, url):
        for attempt in range(6):
            time.sleep(max(0.0, self.last + self.gap - time.time()))
            self.last = time.time()
            try:
                return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60).read()
            except urllib.error.HTTPError as error:
                if error.code not in (429, 503):
                    raise
                self.gap = min(4.0, self.gap * 1.1)
                time.sleep(max(float(error.headers.get("Retry-After") or 0), 8 * (attempt + 1)))
            except OSError:
                time.sleep(3 * (attempt + 1))
        raise RuntimeError(f"gave up on {url}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attribution", type=pathlib.Path)
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--seconds", type=float, default=3600)
    args = parser.parse_args()

    started = time.time()
    folder = args.out / "img"
    folder.mkdir(parents=True, exist_ok=True)
    index = args.out / "rows.jsonl"
    done = {json.loads(line)["id"] for line in index.open(encoding="utf8")} if index.exists() else set()

    with args.attribution.open(encoding="utf8", newline="") as handle:
        rows = [r for r in csv.DictReader(handle)
                if INDOORS.search(r["title"]) and not OUTDOORS.search(r["title"]) and r["pageid"] not in done]
    print(len(rows), "indoor titles to fetch,", len(done), "already here", flush=True)

    client, kept = PoliteClient(), 0
    with index.open("a", encoding="utf8") as out:
        for start in range(0, len(rows), 50):
            batch = {r["pageid"]: r for r in rows[start:start + 50]}
            query = {"action": "query", "pageids": "|".join(batch), "prop": "imageinfo", "iiprop": "url",
                     "iiurlwidth": WIDTH, "format": "json", "formatversion": "2", "maxlag": "5"}
            answer = json.loads(client.get(API + "?" + urllib.parse.urlencode(query)))
            for page in answer.get("query", {}).get("pages", []):
                if time.time() - started > args.seconds:
                    print("time is up", kept, flush=True)
                    return
                info = (page.get("imageinfo") or [{}])[0]
                row = batch[str(page["pageid"])]
                if "thumburl" not in info:
                    continue
                try:
                    data = client.get(info["thumburl"])
                except (urllib.error.HTTPError, RuntimeError) as error:
                    print("skipped", page["pageid"], error, flush=True)
                    continue
                if data[:2] != b"\xff\xd8":
                    continue
                (folder / f"{page['pageid']}.jpg").write_bytes(data)
                out.write(json.dumps({"id": row["pageid"], "title": row["title"], "author": row["author"],
                                      "license": row["license_name"], "page": row["page_url"]},
                                     ensure_ascii=False) + "\n")
                kept += 1
                if kept % 50 == 0:
                    out.flush()
                    print(f"{time.time() - started:.0f}s {kept} panoramas, gap {client.gap:.1f}s", flush=True)
    print("DONE", kept, f"{time.time() - started:.0f}s")


if __name__ == "__main__":
    main()

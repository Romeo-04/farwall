# The photos behind Farwall

Which photos the model learned from, which ones it was tested on, and who took them. A script counted
everything on this page: `ml/scripts/count_photos.py` writes `ml/results/photos.json`.

The photos are not in this repository. They stay in `ml/data/`, which git ignores. The scripts that fetched
them are here, so anyone can get them from the same places.

## How many

| List | Photos | People who took them | What is known about each | Used for |
|---|---|---|---|---|
| 360° photos | 974 | 100, and Poly Haven | Everything: a view with any lens can be cut out | Practice |
| Rooms with a camera note | 1,364 | 549 | Lens and true shape | Practice |
| Rooms without a note | 9,296 | 4,462 | True shape | Practice |
| Not rooms | 3,742 | 3,004 | That it is no room | Practice |
| Validation, lens | 95 | 32 | Lens and true shape | Every choice along the way |
| Validation, stretch | 268 | 200 | True shape | Every choice along the way |
| Validation, not rooms | 93 | 54 | That it is probably no room | The limit for "this is no room" |
| **Final test, lens** | **139** | **100** | Lens and true shape | Once, at the end |
| **Final test, stretch** | **179** | **145** | True shape | Once, at the end |
| Final test, not rooms | 247 | 128 | That it is probably no room | Once, at the end |

The lens photos are used in the stretch tests as well: they are untouched, so their true shape is known.
Another 114 of the 360° photos were left out of practice. Eight of them, by Poly Haven, became the worked
examples on which Python and the browser must agree.

**The lenses.** Very wide means 20 mm or less, wide up to 24.5 mm, normal up to 30 mm, long above that.

| List | Very wide | Wide | Normal | Long | From, to |
|---|---|---|---|---|---|
| Practice | 210 | 252 | 569 | 333 | 9 to 138 mm |
| Validation | 37 | 17 | 31 | 10 | 13 to 45 mm |
| Final test | 24 | 26 | 68 | 21 | 9 to 62 mm |

Half of the final test photos come from a normal lens, mostly a phone's main camera. That is why the
results are also given for each kind of lens.

## Where they come from

**Wikimedia Commons, rooms with a camera note** (`fetch_commons_photos.py`). Photos from 19 kinds of place:
hotel rooms, bedrooms, kitchens, offices, classrooms, castles and more. A photo was taken only when:

- the camera had written down its lens;
- the file still has the shape of a camera picture (3:2, 4:3 or 16:9), because a photo that was cut later
  no longer fits its note;
- the noted size agrees with the file, and digital zoom was off;
- nothing in its name says that it was stitched together or taken with a fisheye lens.

At most 14 photos per person, and lenses up to 60 mm. The first small batch had neither limit: of all 2,388
photos fetched, one person took 70, and 47 have a longer lens.

**Open Images, rooms without a note and other things** (`fetch_open_images.py`). Photos from Flickr that
carry labels such as "Bedroom" or "Kitchen", set by people or, in the big list, by a machine. Nobody says
what lens they were taken with. They are taken as unstretched, because hardly anyone stretches a photo. A few
surely are cut or changed, and those are wrong lessons.

**360° photos.** 127 furnished rooms from Poly Haven (`fetch_polyhaven.py`). The others are from Wikimedia
Commons, found through the list of the CommonsPano dataset (LiteCalib, 2026), and only when the title points
to an indoor place (`fetch_panoramas.py`).

**Sorting rooms from other pictures.** A public scene classifier (Places365) said for each photo how likely it
shows a room (`label_rooms.py`). That is good enough for practice, not for a test.

## Nobody is on both sides

A model that has seen one photo of a hotel room can recognise the next one from the same visit. So the split
is by **person**, not by photo. The name of the author is turned into a code, and the code decides the list.
The same name gets the same code in every source: whoever is in validation or in the final test is left out
of all practice photos.

One hole remains: a person who uses two different names would not be noticed.

## The final test photos

528 photos were candidates. They were laid out on numbered sheets in random order, with no lens, no title and
no name beside them, and each was held against one written rule:

> The inside of a room in a home, hotel, office, school, hospital or restaurant, old or new, with at least two
> of floor, wall, ceiling and furniture in view. Left out: pictures more than half filled by one thing or
> person; lobbies, lounges and other halls, churches, stairways and corridors; museum displays, shops, casinos
> and vehicles; adverts, collages, scans of old prints and pictures made by a computer; fisheye pictures and
> framed pictures.

123 were not rooms. Of the others, at most three per person were kept.

**An AI assistant did this sorting** (Claude, which also wrote the code), before any tool had been tested on
these photos. It agreed with 13 of 13 photos that had been labelled in an earlier round, but that round was its
own too. No person has gone over the list. The sheets are kept in `ml/data/handcheck/`, so somebody can.

`ml/results/test-photos.json` names every photo by number, with a link to its page and its licence.

The model is tested on copies with a longest side of 1,024 pixels or more, not on the small practice size.
`methods.md` explains why that matters.

## Licences

All photos were published under an open licence or without rights reserved. The practice photos come under:

| Source | Licences |
|---|---|
| Open Images | CC BY 2.0 |
| Commons, rooms | CC BY-SA in several versions (927), CC BY in several versions (208), CC0 (127), "Attribution" (47), public domain (46), Free Art License (6), GFDL (3) |
| 360° photos | CC0 (417), CC BY-SA (337), CC BY (211), public domain (9) |

The counts for every list are in `ml/results/photos.json`. Farwall passes none of these photos on. The three
example photos on the site were cut from 360° photos by Poly Haven, which are CC0, and they are in neither the
practice nor the test photos.

## What these photos are not

- **Not listings.** None comes from a booking or rental site. People who sell a room choose, light and edit their
  photos in other ways. How Farwall does on those is not known.
- **Not stretched by others.** The stretched photos in every test were stretched by our own script. Photos that
  somebody stretched by hand and then cut may look different.
- **Not the whole world.** They are photos that volunteers uploaded or that Flickr users shared. Nobody has checked
  which countries or kinds of home are missing.
- **Not free of people.** Some show guests, families or staff. That is one more reason why they are not in this
  repository.

## Getting them again

In `ml/`, with the environment from the README:

```sh
python scripts/fetch_commons_photos.py data/commons
python scripts/fetch_open_images.py data/openimages --more
python scripts/fetch_open_images.py data/openimages_other --not-rooms
python scripts/fetch_polyhaven.py data/polyhaven
python scripts/fetch_panoramas.py ATTRIBUTION_CSV data/panoramas
python scripts/label_rooms.py data/places data/commons data/openimages data/openimages_other
python scripts/fetch_exam_photos.py data
python scripts/count_photos.py data
```

`ATTRIBUTION_CSV` is the list of authors and licences of the
[CommonsPano dataset](https://huggingface.co/datasets/LiteCalib/CommonsPano). `data/places` holds the ResNet-18
of [Places365](https://github.com/CSAILVision/places365) and its two lists of categories.

Wikimedia Commons changes every day: photos are added, renamed and removed. A second download will find other
photos, and the counts above will not come out the same.

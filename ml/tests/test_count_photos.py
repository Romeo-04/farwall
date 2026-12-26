import json

import count_photos
from test_sources import people, root  # noqa: F401  (the made-up data folder)

from farwall import sources


def test_every_list_is_counted_with_its_people_lenses_and_licences(root):  # noqa: F811
    (root / "commons" / "credits.jsonl").write_text(json.dumps(dict(id="commons0", license="CC0")))
    found = count_photos.count(root)
    assert found["known"] == dict(photos=3, people=3, most_by_one=1, licences={"not noted": 2, "CC0": 1}, shortest_mm=13, longest_mm=15,
                                  kinds={"very wide": 3, "wide": 0, "normal": 0, "long": 0})
    assert found["rounds"]["photos"] + found["rounds_val"]["photos"] == 3  # Nobody from validation or test.
    assert found["rounds"]["from"] == {"panoramas": found["rounds"]["photos"]}


def test_the_final_test_counts_only_the_photos_that_were_kept(root):  # noqa: F811
    first = sources.gather(root)["test"][0]
    found = count_photos.count(root, dict(lens=[dict(id=first["id"], license=count_photos.OPEN_IMAGES)], stretch=[]))
    assert found["test"]["photos"] == 3 and found["stretch_test"]["photos"] == 0
    assert found["lens_test"]["licences"] == {"CC BY 2.0": 1} and found["lens_test"]["shortest_mm"] == first["f35"]


def test_the_busiest_person_is_counted_without_a_name():
    rows = [dict(grp="busy", license="CC0")] * 5 + [dict(grp="calm", license="CC0")]
    assert count_photos.count_one(rows)["most_by_one"] == 5 and count_photos.count_one([])["most_by_one"] == 0


def test_the_counts_hold_no_names(root):  # noqa: F811
    written = json.dumps(count_photos.count(root))
    assert not any(name in written for split in ("train", "val", "test") for name in people(split, 3))

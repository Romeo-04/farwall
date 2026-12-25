import numpy as np

import fetch_polyhaven


def test_furnished_rooms_come_first_and_photo_studios_are_left_out():
    listed = {
        "white_studio": dict(categories=["indoor", "studio"], tags=["bed", "chair", "window"]),
        "old_mine": dict(categories=["indoor"], tags=["mine", "door"]),
        "hall": dict(categories=["indoor"], tags=["hall"]),
        "bedroom_1": dict(categories=["indoor"], tags=["bed", "chair", "window"]),
        "nothing": dict(categories=["indoor"], tags=["concrete"]),
    }
    assert fetch_polyhaven.rooms(listed) == ["bedroom_1", "hall"]


def test_a_dark_and_a_bright_file_of_one_room_give_the_same_photo():
    light = np.random.default_rng(0).uniform(0.01, 3, (32, 64, 3)).astype(np.float32)
    photo, brighter = fetch_polyhaven.as_photo(light), fetch_polyhaven.as_photo(light * 40)
    assert photo.dtype == np.uint8 and 90 < photo.mean() < 180
    assert np.abs(photo.astype(int) - brighter).max() <= 1

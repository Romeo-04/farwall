"""The log of tries compares like with like, and knows the network that is in use."""

import json

import numpy as np

import grade_runs


class Photos:
    """Stands in for the validation photos, and remembers what it was shown."""

    def grade(self, ask):
        self.whole = ask(None)
        return dict(lens_miss=0.08, few_each_miss=0.09, even_miss=0.1, stretch_rank=0.8, wide_rank=0.97, score=0.18)

    def grade_parts(self, ask):
        self.parts = ask(None)
        return dict(score=0.2, stretch_rank=0.79, stretch_rank_middle=0.77)


def test_a_network_for_whole_photos_is_graded_twice():
    photos = Photos()
    marks = grade_runs.grade(lambda pictures: np.arange(7.0)[None], photos, whole=True)
    assert marks == dict(second_look=0.79, lens_miss=0.08, few_each_miss=0.09, even_miss=0.1, stretch_rank=0.8)
    assert photos.whole.tolist() == [[0, 1, 2, 3, 4, 5, 6]]
    assert photos.parts.tolist() == [[1, 6]], "for its second look, only the shape and its spread count"


def test_a_network_for_parts_only_gets_no_marks_for_whole_photos():
    photos = Photos()
    assert grade_runs.grade(lambda pictures: np.array([[0.3, 0.1]]), photos, whole=False) == dict(second_look=0.79)
    assert photos.parts.tolist() == [[0.3, 0.1]] and not hasattr(photos, "whole")


def test_the_network_in_use_is_in_the_log():
    used = json.loads((grade_runs.ROOT / "contract/model.json").read_text(encoding="utf8"))["made_from"]["run"]
    assert used in [grade_runs.run_of(file) for file, *_ in grade_runs.TRIES]

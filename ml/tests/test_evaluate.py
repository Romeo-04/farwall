"""The scores of the final test, tried on made-up answers where the right result is known."""

import json

import numpy as np
import pytest

import evaluate
from farwall import exam, sources

LENSES = [13, 14, 26, 26, 24, 50]
ABOUT = dict(sha256="abc", bytes=5, made_from=dict(run="none"))
# With so few photographers some draws hold no wide lens at all. Those draws are left out.
pytestmark = [pytest.mark.filterwarnings("ignore:Mean of empty slice"), pytest.mark.filterwarnings("ignore:invalid value")]


@pytest.fixture(autouse=True)
def few_draws(monkeypatch):
    monkeypatch.setattr(evaluate, "DRAWS", 60)


def photos():
    lens = [dict(id=i, f35=mm, grp=f"person {i // 2}") for i, mm in enumerate(LENSES)]
    return dict(lens=lens, stretch=[dict(id=f"room {i}", author=f"Someone {i}") for i in range(4)],
                other=[dict(id=i, f35=26, grp="person 9") for i in (7, 8)])


def farwall(read=LENSES, stretches=lambda s, i: s + i / 1000):
    """Answers in the form `ask_farwall` gives them. `read` holds the lens that was read from each photo."""
    test = photos()
    lens = [dict(id=r["id"], lens=[mm, mm / 1.2, mm * 1.2], is_room=True, once=mm, mirrored=mm) for r, mm in zip(test["lens"], read)]

    def line(row, s, i):
        value = stretches(s, i)
        return dict(id=row["id"], stretch=[value, value / 1.1, value * 1.1], spread=0.1 + i / 100,
                    verdict="wider" if value > 1.15 else "none", once=value, mirrored=value)
    rows = test["stretch"] + test["lens"]
    return dict(tool="Farwall", bytes=5, model="abc", lens=lens, no_rooms_known=[True, False],
                stretch={str(s): [line(r, s, i) for i, r in enumerate(rows)] for s in exam.STRETCHES})


def lens_only(read):
    return dict(tool="Some tool", bytes=100, lens=[dict(id=i, lens=mm) for i, mm in enumerate(read)], stretch={})


def test_right_answers_get_the_best_scores():
    full, page = evaluate.score(photos(), dict(farwall=farwall()), ABOUT)
    lens = full["lens"]["farwall"]
    assert lens["miss"] == lens["even_miss"] == [0, 0, 0]
    assert lens["wide_rank"][0] == 1 and (lens["wide_found"], lens["wide_wrongly"]) == (2, 0)
    assert lens["in_range"][0] == 1
    assert page["stretch"]["farwall"][0] == 1
    assert page["model"] == ABOUT["sha256"], "the site refuses results of another model"
    assert page["called_wider"] == {"1.0": 0, "1.1": 0, "1.2": 1, "1.3": 1}
    assert page["called_narrower"] == {"1.0": 0, "1.1": 0, "1.2": 0, "1.3": 0}
    assert full["doubt"] == dict(no_rooms_known=0.5, rooms_refused=0)
    assert (full["counts"]["no_rooms"], full["counts"]["no_rooms_people"]) == (2, 1)


def test_every_kind_of_lens_gets_a_miss_of_its_own():
    full, _ = evaluate.score(photos(), dict(farwall=farwall(read=[13, 14, 13, 26, 24, 100])), ABOUT)
    lens = full["lens"]["farwall"]
    assert lens["by_kind"] == {"very wide": [0, 2], "wide": [0, 1], "normal": [0.5, 2], "long": [1, 1]}
    assert lens["even_miss"][0] == pytest.approx((0 + 0 + 0.5 + 1) / 4)


def test_a_tool_is_scored_by_photo_and_not_by_order():
    mixed = lens_only([26, 14, 26, 26, 24, 50])
    mixed["lens"].reverse()
    full, _ = evaluate.score(photos(), dict(farwall=farwall(), other=mixed), ABOUT)
    assert full["lens"]["other"]["wide_found"] == 1
    assert full["lens"]["other"]["within_25"] == pytest.approx(5 / 6, abs=1e-4)
    assert full["lens"]["always"]["wide_found"] == 0


def test_a_tool_that_cannot_see_a_stretch_gets_no_score_for_it():
    full, page = evaluate.score(photos(), dict(farwall=farwall(), other=lens_only(LENSES)), ABOUT)
    assert list(page["stretch"]) == ["farwall"] and "other" in page["lens"]
    assert page["names"] == dict(farwall="Farwall", other="Some tool")


def test_a_reader_that_sees_nothing_is_a_coin_flip():
    rng = np.random.default_rng(1)
    guess = {(s, i): float(rng.lognormal(0, 0.1)) for s in exam.STRETCHES for i in range(10)}
    _, page = evaluate.score(photos(), dict(farwall=farwall(stretches=lambda s, i: guess[s, i])), ABOUT)
    value, low, high = page["stretch"]["farwall"]
    assert low < 0.5 < high and low <= value <= high


def test_no_tool_may_leave_a_photo_out():
    short = lens_only(LENSES[:-1])
    with pytest.raises(KeyError):
        evaluate.score(photos(), dict(farwall=farwall(), other=short), ABOUT)


def test_the_page_lists_every_photo_from_the_widest_lens_to_the_longest():
    _, page = evaluate.score(photos(), dict(farwall=farwall()), ABOUT)
    assert [dot[0] for dot in page["dots"]] == sorted(LENSES)
    assert all(low < read < high for _, read, low, high in page["dots"])


def test_only_checked_photos_are_in_the_final_test(tmp_path, monkeypatch):
    lists = dict(test=[dict(id=1), dict(id=2)], plain_test=[dict(id="a"), dict(id="b")], test_other=[dict(id=3)],
                 val=[dict(id=4)], plain_val=[dict(id="c")], val_other=[dict(id=5)])
    monkeypatch.setattr(sources, "gather", lambda root: lists)
    monkeypatch.setattr(exam, "RESULTS", tmp_path / "results")
    exam.RESULTS.mkdir()
    (exam.RESULTS / "test-photos.json").write_text(json.dumps(dict(lens=[dict(id=2)], stretch=[dict(id="a")])))
    test, folder = exam.final_test(tmp_path)
    assert test == dict(lens=[dict(id=2)], stretch=[dict(id="a")], other=[dict(id=3)]) and folder == exam.RESULTS
    practice, elsewhere = exam.final_test(tmp_path, practice=True)
    assert practice == dict(lens=[dict(id=4)], stretch=[dict(id="c")], other=[dict(id=5)]) and elsewhere != folder

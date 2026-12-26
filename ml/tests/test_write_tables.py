"""The tables in the documents say what the final test found, and nothing else."""

import pytest

import write_tables as tables

LENS = dict(miss=[0.09, 0.08, 0.11], even_miss=[0.125, 0.1, 0.15], within_25=0.9, wide_rank=[0.96, 0.9, 1.0], wide_found=20, wide_wrongly=3,
            in_range=[0.81, 0.7, 0.9], by_kind={"very wide": [0.05, 24], "long": [0.3, 2]})
RESULTS = dict(
    counts=dict(lens_photos=139, lens_people=100, very_wide=24, stretch_photos=318, stretch_people=245, no_rooms=247, no_rooms_people=128),
    names=dict(farwall="Farwall", other="Other tool"), bytes=dict(farwall=5043468, other=107_000_000),
    lens=dict(farwall=LENS, other={k: v for k, v in LENS.items() if k != "in_range"}, always={k: v for k, v in LENS.items() if k != "in_range"}),
    stretch=dict(all=dict(farwall={s: dict(rank=[0.849, 0.82, 0.87], typical=1.2) for s in ("1.1", "1.2", "1.3")})),
    verdicts=dict(called_wider={"1.0": [0.05, 0.03, 0.07], "1.2": [0.43, 0.4, 0.5]}, called_narrower={"1.0": 0.04, "1.2": 0.0}, surest_third=0.9),
    ways=dict(once=dict(miss=0.1, stretch_rank=0.77), mirrored=dict(miss=0.095, stretch_rank=0.78)),
    doubt=dict(no_rooms_known=0.87, rooms_refused=0.03),
    tries=dict(lens_photos=95, stretch_photos=268, used="06", tries=[
        dict(run="06", new="The small network", numbers=2_540_000, lens_miss=0.08, even_miss=0.1, stretch_rank=0.804, second_look=0.8),
        dict(run="teacher", new="The teacher", numbers=24_990_000, second_look=0.837)]))


def test_a_missed_target_is_called_missed():
    lines = {line.split(" | ")[0].strip("| "): line for line in tables.targets(RESULTS).splitlines()}
    assert "9.0%" in lines["M1"] and lines["M1"].endswith("met |")
    assert "12.5%" in lines["M1b"] and "**missed**" in lines["M1b"]
    assert "0.849" in lines["M3"] and "**missed**" in lines["M3"]
    assert "5.0 MB" in lines["M5"] and lines["M5"].endswith("met |")


def test_every_table_can_be_written_and_has_even_rows():
    for name, write in tables.TABLES.items():
        lines = write(RESULTS).splitlines()
        assert len(lines) > 2 and len({line.count("|") for line in lines}) == 1, name


def test_a_tool_without_an_answer_says_so():
    line = next(line for line in tables.stretch(RESULTS).splitlines() if "Other tool" in line)
    assert "cannot tell" in line


def test_the_log_shows_which_network_is_in_use_and_what_a_teacher_cannot_do():
    used, teacher = tables.tries(RESULTS).splitlines()[2:]
    assert used == "| **The small network (in use)** | 2.5 M | 8.0% | 10.0% | 0.804 | 0.800 |"
    assert teacher == "| The teacher | 25.0 M | not asked | not asked | not asked | 0.837 |"


def test_only_the_marked_places_change():
    text = "Before.\n<!-- table: doubt -->\nold 99%\n<!-- end -->\nAfter 99%.\n"
    new = tables.fill(text, RESULTS)
    assert new.startswith("Before.\n<!-- table: doubt -->\n\n| ") and new.endswith("|\n\n<!-- end -->\nAfter 99%.\n")
    assert "old" not in new and tables.fill(new, RESULTS) == new


def test_a_misspelled_place_is_not_passed_over():
    with pytest.raises(KeyError):
        tables.fill("<!-- table: lenz -->\n<!-- end -->\n", RESULTS)
    with pytest.raises(ValueError):
        tables.fill("<!-- table: lens -->\nno end\n", RESULTS)


@pytest.mark.skipif(not all(file.exists() for file in tables.RESULTS), reason="the final test has not been run")
@pytest.mark.parametrize("name", tables.DOCUMENTS)
def test_the_documents_hold_the_numbers_of_the_final_test(name):
    text = (tables.ROOT / name).read_text(encoding="utf8")
    assert "<!-- table: " in text
    assert text == tables.fill(text, tables.read_results()), "run scripts/write_tables.py"

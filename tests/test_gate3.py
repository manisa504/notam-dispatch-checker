"""Gate 3: matching, briefings and explanations."""
import json
from pathlib import Path

import pytest

from notam_checker import dataset, explain, matching, pipeline
from notam_checker.dataset import Record
from notam_checker.matching import Entry, Flight, Stop

ROOT = Path(__file__).resolve().parents[1]
FLIGHT = Flight("DEMO1", (
    Stop("departure", "KAAA", "2027-01-15T14:00", "09L", ("A", "B4")),
    Stop("destination", "KBBB", "2027-01-15T16:00", "18", ("K",)),
    Stop("alternate", "KCCC", "2027-01-15T17:00"),
))


def rec(airport, item, kind="runway", status="restricted", ops="TAKEOFFS,LANDINGS"):
    return Record(airport, kind, item, status, ops, "ltd")


def entry(*records, start="2027-01-15T12:00", end="2027-01-15T18:00", reasons=(), text="A) KAAA E)TEXT", key="N1"):
    return Entry(key, text, start, end, tuple(records), tuple(reasons))


def levels(*entries):
    return [(i.key, i.level) for i in matching.brief(FLIGHT, entries)]


@pytest.mark.parametrize("record,level", [
    (rec("KAAA", "9L"), "critical"),
    (rec("KAAA", "ALL"), "critical"),
    (rec("KAAA", "09R"), "advice"),
    (rec("KAAA", "09R", status="information"), None),
    (rec("KAAA", "09R", status="open"), None),
    (rec("KCCC", "31", ops="TAKEOFFS"), "advice"),
    (rec("KZZZ", "09L"), None),
    (rec("KAAA", "09L", ops="LANDINGS"), "advice"),
    (rec("KBBB", "18", ops="TAKEOFFS"), "advice"),
    (rec("KBBB", "36", ops="TAKEOFFS"), "advice"),
    (rec("KBBB", "18", ops="LANDINGS"), "critical"),
    (rec("KAAA", "09L", status="information"), "advice"),
    (rec("KCCC", "31"), "major"),
    (rec("KAAA", "KAAA", "airport"), "critical"),
    (rec("KBBB", "KBBB", "airport", status="open"), "advice"),
    (rec("KCCC", "KCCC", "airport"), "major"),
    (rec("KAAA", "A", "taxiway"), "major"),
    (rec("KAAA", "TWY ALPHA", "taxiway"), "major"),
    (rec("KAAA", "BRAVO 4", "taxiway"), "major"),
    (rec("KAAA", "C WITH B4", "taxiway"), "major"),
    (rec("KAAA", "B", "taxiway"), None),
    (rec("KCCC", "A", "taxiway"), None),
])
def test_fr_03_plain_code_matches_records_to_the_flight(record, level):
    assert levels(entry(record)) == ([("N1", level)] if level else [])


@pytest.mark.parametrize("start,end,shown", [
    ("2027-01-15T10:00", "2027-01-15T12:59", False),
    ("2027-01-15T10:00", "2027-01-15T13:00", True),
    ("2027-01-15T15:00", None, True),
    ("2027-01-15T15:01", None, False),
    ("2027-01-10T00:00", None, True),
])
def test_fr_03_the_time_window_is_sixty_minutes_each_side(start, end, shown):
    assert bool(levels(entry(rec("KAAA", "09L"), start=start, end=end))) is shown


def test_us_01_most_serious_first_and_each_notice_once():
    items = [entry(rec("KBBB", "18", status="open"), key="N1"),
             entry(rec("KAAA", "A", "taxiway"), key="N2"),
             entry(key="N3", reasons=("no item was found",)),
             entry(rec("KBBB", "18"), key="N4"),
             entry(rec("KAAA", "9L"), rec("KAAA", "ALL"), key="N5")]
    assert levels(*items) == [("N5", "critical"), ("N4", "critical"), ("N3", "undecided"), ("N2", "major"), ("N1", "advice")]


@pytest.mark.parametrize("text,records,shown", [
    ("A) KAAA E)?", (), True),
    ("no location", (), True),
    ("A) KZZZ E)?", (), False),
    ("A) KZZZ E)?", (rec("KBBB", "01"),), True),
])
def test_ac_02_undecided_notices_are_never_dropped(text, records, shown):
    assert levels(entry(*records, reasons=("doubt",), text=text)) == ([("N1", "undecided")] if shown else [])


def test_fr_07_every_item_carries_the_original_text():
    item = matching.brief(FLIGHT, [entry(rec("KAAA", "09L"), text="A) KAAA E)RWY 09L/27R CLSD")])[0]
    assert item.text == "A) KAAA E)RWY 09L/27R CLSD"


ITEM = matching.Item("N1", "critical", "departure", "KAAA", (rec("KAAA", "09L"),), "A) KAAA E)RWY 09L/27R CLSD DUE WIP",
                     "2027-01-15T12:00", "2027-01-15T18:00", ())


@pytest.mark.parametrize("sentence,good", [
    ("Runway 09L at KAAA is closed for work, so the departure cannot use it.", True),
    ("Runway 09L at KAAA is closed, use 09R instead.", False),
    ("Runway 09L at KAAA is closed until 19:00.", False),
    ("Runway 09L at KAAA is closed. KXYZ is open.", False),
    ("", False),
])
def test_t303_the_explanation_may_not_add_facts(sentence, good):
    assert (explain.problem(sentence, ITEM, FLIGHT) is None) is good


def test_t303_closed_needs_support_in_the_notice():
    item = matching.Item("N1", "critical", "departure", "KAAA", (rec("KAAA", "09L"),), "A) KAAA E)RWY 09L LTD TO CODE C",
                         "2027-01-15T12:00", None, ())
    assert explain.problem("Runway 09L at KAAA is closed.", item, FLIGHT)
    assert explain.problem(explain.fixed(item, FLIGHT), item, FLIGHT) is None


def test_t301_fifty_scenarios_are_complete_and_invented():
    data = json.loads((ROOT / "data" / "scenarios.json").read_text())
    assert len(data["scenarios"]) == 50 and "invented" in data["note"].lower()
    keys = [n["key"] for s in data["scenarios"] for n in s["notices"]]
    assert len(keys) == len(set(keys))
    assert {n["expected"] for s in data["scenarios"] for n in s["notices"]} == {"critical", "undecided", "major", "advice", None}


@pytest.mark.skipif(not dataset.KNOTS.exists(), reason="the raw dataset is not in the repository")
def test_t301_no_scenario_text_comes_from_the_dataset():
    known = {n.text for n in dataset.load()}
    data = json.loads((ROOT / "data" / "scenarios.json").read_text())
    assert not [n["key"] for s in data["scenarios"] for n in s["notices"] if n["text"] in known]


@pytest.mark.parametrize("text,records,doubt", [
    ("RWY 09L/27R CLSD EXC TAX", (rec("KAAA", "09L", ops="TAKEOFFS"),), True),
    ("RWY 09L/27R CLSD EXC LDG", (rec("KAAA", "09L", ops="LANDINGS"),), True),
    ("RWY 09L/27R CLSD EXC LDG", (rec("KAAA", "09L", ops="TAKEOFFS"),), False),
    ("RWY 09L/27R CLSD", (rec("KAAA", "09L"),), False),
    ("RWY 09L/27R NOT CLSD", (rec("KAAA", "09L", status="open"),), True),
])
def test_fr_04_doubt_about_the_operation_goes_to_a_person(text, records, doubt):
    notice = dataset.Notice("runway:T", "runway", "A) KAAA E)" + text, ())
    assert bool(pipeline.doubts(notice, records)) is doubt


def test_fr_04_a_closure_read_as_open_goes_to_a_person():
    notice = dataset.Notice("airport:T", "airport", "A) KAAA E)AD OPEN 0400-0900. AD CLSD 0900-1300", ())
    assert pipeline.doubts(notice, (rec("KAAA", "KAAA", "airport", status="open"),))
    assert not pipeline.doubts(notice, (rec("KAAA", "KAAA", "airport"),))


def notam(text, kind="airport"):
    return dataset.Notice(f"{kind}:T", kind, "A) KAAA E)" + text, ())


@pytest.mark.parametrize("text,status,doubt", [
    ("AD CANNOT BE CHOSEN AS ALTERNATE AD", "restricted", True),
    ("AD NOT AVBL AS ALTN FOR INTL FLT", "restricted", True),
    ("AD CLOSED. NO DIVERTS ACCEPTED", "restricted", True),
    ("AD AVBL AS ALTN", "open", False),
    ("RWY 09 NOT AVBL. ALTERNATE APCH PROCEDURES IN PROGRESS", "restricted", False),
    ("AD CAT 7 FOR FIRE FIGHTING REDUCED TO CAT 5", "information", True),
    ("ACFT WITH WINGSPAN 24M OR MORE NEED PPR", "information", True),
    ("BOEING 767 ACFT ARR NOT PROVIDED", "information", True),
    ("ACFT WITH WINGSPAN 24M OR MORE NOT ACCEPTED", "restricted", False),
    ("AD CAT 6 FOR FIRE FIGHTING PROVIDED", "open", False),
    ("FUEL NOT AVBL", "information", False),
])
def test_fr_04_alternate_and_aircraft_limits_go_to_a_person(text, status, doubt):
    assert bool(pipeline.doubts(notam(text), (rec("KAAA", "KAAA", "airport", status=status),))) is doubt


def names(text, *answer):
    n = notam(text, "taxiway")
    records = pipeline.expand(n, tuple(rec("KAAA", a, "taxiway", ops="taxiway_closure") for a in answer))
    return [r.item_id for r in records], bool(pipeline.doubts(n, records))


@pytest.mark.parametrize("text,answer,expected,doubt", [
    ("TWY E2,E5 THRU E8 CLSD", ("E2", "E5"), ["E2", "E5", "E6", "E7", "E8"], False),
    ("TWY E5 THRU E7 CLSD", ("E5", "E6", "E7"), ["E5", "E6", "E7"], False),
    ("TWY A THRU D CLSD", ("A", "D"), ["A", "D"], True),
    ("TWY A5 THRU B7 CLSD", ("A5", "B7"), ["A5", "B7"], True),
    ("TWY A9 THRU A5 CLSD", ("A9", "A5"), ["A9", "A5"], True),
    ("TWY E5 THRU E7 CLSD, TWY K CLSD", ("K",), ["K"], True),
    ("TWY K CLSD MON THRU FRI", ("K",), ["K"], True),
])
def test_fr_04_ranges_are_written_out_or_go_to_a_person(text, answer, expected, doubt):
    assert names(text, *answer) == (expected, doubt)


def test_fr_03_every_briefing_sentence_is_written_by_code_and_names_the_operation():
    item = matching.brief(FLIGHT, [entry(rec("KAAA", "09R", ops="LANDINGS"), text="A) KAAA E)RWY 09R CLSD FOR LDG")])[0]
    sentence = explain.fixed(item, FLIGHT)
    assert "09R" in sentence and "landings" in sentence and "takeoffs" not in sentence and "planned" in sentence
    assert explain.problem(sentence, item, FLIGHT) is None


def test_t301_review_sheet_holds_every_written_answer():
    from notam_checker import review
    sheet = (ROOT / "reports" / "gate3_scenarios.md").read_text()
    assert sheet == review.text(), "Run python -m notam_checker.review"
    for s in json.loads((ROOT / "data" / "scenarios.json").read_text())["scenarios"]:
        part = sheet.split("## All flights")[1].split(f"### {s['id']}:")[1].split("\n### ")[0]
        for n in s["notices"]:
            row = next(line for line in part.splitlines() if line.startswith(f"| {n['key']} |"))
            assert n["text"] in row and f"**{review.NAMES[n['expected']]}**" in row


def test_no_report_is_empty():
    assert not [p.name for p in (ROOT / "reports").rglob("*") if p.is_file() and not p.read_bytes().strip()]

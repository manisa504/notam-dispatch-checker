"""Gate 6: the public demo shows stored results only. The browser tests are in demo/tests."""
import json
import re

import pytest

from notam_checker import demo, explain, matching
from notam_checker.dataset import ROOT, Record

DATA = json.loads((ROOT / "demo" / "src" / "cases.json").read_text())
FLIGHTS = DATA["flights"]


def rebuild(flight, choice=None):
    """Run the matcher again on the records that the demo shows."""
    plan = matching.Flight(flight["name"], tuple(matching.Stop(**{**s, "taxiways": tuple(s["taxiways"])}) for s in flight["stops"]))
    entries = []
    for n in flight["notices"]:
        chosen = n.get("choices", {}).get(choice)
        records, reasons = (chosen["records"], ()) if chosen else (n["records"], n["reasons"])
        entries.append(matching.Entry(n["key"], n["text"], n["start"], n["end"], tuple(Record(**r) for r in records), tuple(reasons)))
    return [{"key": i.key, "level": i.level, "role": i.role, "sentence": explain.fixed(i, plan)} for i in matching.brief(plan, entries)]


def test_demo_has_four_flights_and_one_undecided_notice():
    assert len(FLIGHTS) == 4
    assert [i["key"] for f in FLIGHTS for i in f["briefing"] if i["level"] == "undecided"] == ["S26-2"]
    assert any(i["level"] == "undecided" for i in FLIGHTS[0]["briefing"]), "the first screen shows it"


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda f: f["id"])
def test_fr_03_demo_briefing_is_what_the_matcher_returns(flight):
    assert flight["briefing"] == rebuild(flight)
    for n in flight["notices"]:
        for name, choice in n.get("choices", {}).items():
            assert choice["briefing"] == rebuild(flight, name)
            assert not any(i["level"] == "undecided" for i in choice["briefing"])


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda f: f["id"])
def test_demo_levels_are_the_stored_gate_3_result(flight):
    stored = next(b for b in json.loads((ROOT / "reports" / "gate3.json").read_text())["briefings"] if b["id"] == flight["id"])
    assert [(i["key"], i["level"], i["sentence"]) for i in flight["briefing"]] == \
        [(i["key"], i["level"], i["explanation"]) for i in stored["items"]]


@pytest.mark.parametrize("flight", FLIGHTS, ids=lambda f: f["id"])
def test_fr_07_every_notice_is_original_text_and_every_mark_is_inside_it(flight):
    scenario = next(s for s in matching.load_scenarios() if s["id"] == flight["id"])
    assert [n["text"] for n in flight["notices"]] == [n["text"] for n in scenario["notices"]]
    shown = {i["key"] for i in flight["briefing"]}
    for n in flight["notices"]:
        assert "".join(p["text"] for p in n["parts"]) == n["text"]
        assert any(p["field"] == "airport" for p in n["parts"])
        assert bool(n["hidden_because"]) == (n["key"] not in shown)


def test_marks_name_the_words_behind_each_field():
    parts = {n["key"]: {(p["field"], p["text"]) for p in n["parts"] if p["field"]} for f in FLIGHTS for n in f["notices"]}
    assert parts["S26-2"] == {("airport", "KSTL"), ("item", "12R"), ("item", "30L"), ("status", "CLSD"), ("doubt", "EXC XNG")}
    assert ("operation", "LDG") in parts["S03-2"] and ("section", "BTN TWY B AND TWY C") in parts["S01-3"]
    assert parts["S40-1"] == {("airport", "KIND")}


def test_demo_names_the_notice_that_the_system_read_wrongly():
    wrong = [n for f in FLIGHTS for n in f["notices"] if n.get("known_error")]
    assert [n["key"] for n in wrong] == ["S40-1"]


def test_demo_gives_no_accuracy_number_and_says_what_it_is():
    text = " ".join(p.read_text() for p in (ROOT / "demo" / "src").glob("*.jsx")) + (ROOT / "demo" / "index.html").read_text()
    assert not re.search(r"\d(?:\.\d+)?\s?%", text)
    assert "invented" in text and "not an operational aviation tool" in text


def test_demo_policy_blocks_every_network_call():
    headers = json.loads((ROOT / "demo" / "vercel.json").read_text())["headers"][0]["headers"]
    policy = next(h["value"] for h in headers if h["key"] == "Content-Security-Policy")
    assert "default-src 'none'" in policy and "connect-src 'none'" in policy and "unsafe" not in policy


def test_builder_makes_the_same_file():
    if not demo.stored_answers_exist():
        pytest.skip("the stored model answers are not in the repository")
    assert demo.build() == DATA

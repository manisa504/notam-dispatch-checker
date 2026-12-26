"""Gate 1: scoring, keyword rules and the shape of the model answer."""
import json

import pytest

from notam_checker import prompt, rules, scoring
from notam_checker.dataset import Notice, Record


def rec(item, status="restricted", kind="runway", detail="TAKEOFFS,LANDINGS", label="ltd", airport="KDEM"):
    return Record(airport, kind, item, status, detail, label)


def make(text, kind, *records):
    return Notice(f"{kind}:T1", kind, text, tuple(records))


def found(text, kind):
    return {(r.item_id, r.status) for r in rules.extract(make(text, kind))}


def test_scoring_ignores_leading_zero_and_order():
    gold = make("", "runway", rec("06R"), rec("24L", detail="LANDINGS,TAKEOFFS"))
    result = scoring.score([gold], {gold.key: (rec("24L"), rec("6R"))})["all"]
    assert (result["exact_match"], result["restriction_recall"], result["restrictions_missed"]) == (1.0, 1.0, 0)


def test_ac_01_missed_restriction_is_counted_apart():
    gold = make("", "runway", rec("13"), rec("31"), rec("09", "open", label="open"))
    result = scoring.score([gold], {gold.key: (rec("13"), rec("31", "open"), rec("09", "open"))})["all"]
    assert (result["restrictions"], result["restrictions_caught"], result["restrictions_missed"]) == (3 - 1, 1, 1)


def test_scoring_counts_a_missing_answer_as_missed():
    gold = make("", "runway", rec("13"))
    assert scoring.score([gold], {})["all"]["restrictions_missed"] == 1


def test_scoring_counts_false_restrictions():
    gold = make("", "runway", rec("13", "open", label="open"))
    result = scoring.score([gold], {gold.key: (rec("13"), rec("31"))})["all"]
    assert result["false_restrictions"] == 2


def test_scoring_matches_repeated_taxiway_by_section():
    a = rec("A", kind="taxiway", detail="taxiway_closure; C5 - C8", label="taxiway_closure")
    b = rec("A", kind="taxiway", detail="taxiway_closure; EAST OF C9", label="taxiway_closure")
    gold = make("", "taxiway", a, b)
    assert scoring.score([gold], {gold.key: (b, a)})["all"]["exact_match"] == 1.0
    assert scoring.score([gold], {gold.key: (b,)})["all"]["restrictions_missed"] == 1


@pytest.mark.parametrize("text,expected", [
    ("A) KDEM E)RWY 13/31 CLSD", {("13", "restricted"), ("31", "restricted")}),
    ("A) KDEM E)RUNWAY CLOSED DUE WIP", {("ALL", "restricted")}),
    ("A) KDEM E)RWY 08/26 NOT CLSD AS SPECIFIED IN AIP", {("08", "open"), ("26", "open")}),
    ("A) KDEM E)RWY 01L/19R CLOSED. RWY 01R/19L OPEN.",
     {("01L", "restricted"), ("19R", "restricted"), ("01R", "open"), ("19L", "open")}),
    ("A) KDEM E)RWY 12: TORA 2550M LDA 2100M", {("12", "information")}),
])
def test_rules_runway(text, expected):
    assert found(text, "runway") == expected


def test_rules_runway_operation():
    assert rules.extract(make("A) KDEM E)RWY 19 CLSD FOR LDG", "runway"))[0].restriction == "LANDINGS"
    assert rules.extract(make("A) KDEM E)RWY 07/25 CLSD EXC TKOF", "runway"))[0].restriction == "LANDINGS"


@pytest.mark.parametrize("text,status", [
    ("A) KDEM E)AD CLSD DUE SNOW", "restricted"),
    ("A) KDEM E)AD OPR HR: MON 0600-1130 TUE CLSD", "open"),
    ("A) KDEM E)AVGAS NOT AVBL", "information"),
])
def test_rules_airport(text, status):
    assert found(text, "airport") == {("KDEM", status)}


def test_rules_taxiway():
    records = rules.extract(make("A) KDEM E)TWY A BTN TWY B AND TWY C, TWY D1 AND E2 CLSD", "taxiway"))
    assert [(r.item_id, r.restriction) for r in records] == [
        ("A", "taxiway_closure; TWY B - TWY C"), ("D1", "taxiway_closure"), ("E2", "taxiway_closure")]
    records = rules.extract(make("A) KDEM E)TWY K(BTN K3 AND SPOT 12),K(INT OF K3),H-CLSD DUE TO CONST", "taxiway"))
    assert [(r.item_id, r.label) for r in records] == [
        ("K", "taxiway_closure"), ("K WITH K3", "intersection_closure"), ("H", "taxiway_closure")]


def test_fr_01_model_answer_becomes_records():
    answer = {"items": [{"airport": "KDEM", "identifier": "13", "status": "restricted", "operations": "LANDINGS",
                         "taxiway_label": "none", "section": ""}]}
    assert prompt.to_records(answer, "runway") == (rec("13", detail="LANDINGS"),)
    answer["items"][0] |= {"identifier": "A", "taxiway_label": "taxiway_closure", "section": "TWY B - TWY C"}
    assert prompt.to_records(answer, "taxiway")[0].restriction == "taxiway_closure; TWY B - TWY C"


def test_prompt_schema_is_strict():
    item = prompt.SCHEMA["properties"]["items"]["items"]
    assert item["additionalProperties"] is False and set(item["required"]) == set(item["properties"])
    json.dumps(prompt.SCHEMA)


def test_wrong_answer_shape_is_reported():
    item = {"airport": "KDEM", "identifier": "13", "status": "closed", "operations": "LANDINGS",
            "taxiway_label": "none", "section": ""}
    assert prompt.check({"items": [item]}) == "invalid status"
    assert prompt.check({"items": [{**item, "status": "open"}]}) is None
    assert prompt.check({"items": [{"airport": "KDEM"}]}) == "wrong fields"
    assert prompt.check({}) == "no item list"


def test_errors_are_named():
    from notam_checker import baseline
    gold = make("", "runway", rec("13"), rec("31"), rec("09"))
    names = [name for name, _ in baseline.errors(gold, (rec("13", "open"), rec("31", detail="LANDINGS"), rec("36")))]
    assert sorted(names) == ["runway: item added", "runway: item not returned",
                             "runway: status restricted read as open", "runway: wrong operations"]

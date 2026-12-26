"""Gate 0: loading, label mapping and the split."""
import json
from collections import Counter
from pathlib import Path

import pytest

from notam_checker import dataset, split
from notam_checker.dataset import Notice

ROOT = Path(__file__).resolve().parents[1]
needs_data = pytest.mark.skipif(not dataset.KNOTS.exists(), reason="data/raw is not downloaded")


def raw(fields, category="runway", text="A) KDEM E)RWY 13/31 CLSD\n)\nNNNN", id="X1/24"):
    return {"id": id, "category": category, "raw_text": text, "manual_fields": fields}


def test_clean_text_removes_the_message_ending():
    assert dataset.clean(" A) KDEM E)RWY 13/31\r\n CLSD\n\n)\nNNNN") == "A) KDEM E)RWY 13/31 CLSD"


def test_fr_01_reads_both_label_shapes():
    row = {"airport": "KDEM", "runway": "13", "status_type": "ltd", "affect_region": "LANDINGS"}
    many = dataset.records(raw({"rows": [row, {**row, "runway": 31}]}))
    one = dataset.records(raw(row))
    assert [r.item_id for r in many] == ["13", "31"]
    assert one[0] == many[0]
    assert (one[0].airport, one[0].item_type, one[0].status, one[0].restriction) == (
        "KDEM", "runway", "restricted", "LANDINGS")


@pytest.mark.parametrize("label,status", [("ltd", "restricted"), ("open", "open"), ("tips", "information")])
def test_fr_01_maps_airport_status(label, status):
    record = dataset.records(raw({"airport": "KDEM", "restriction_Type": label, "affect_region": None}, "airport"))[0]
    assert (record.item_id, record.status, record.label) == ("KDEM", status, label)


def test_fr_01_taxiway_intersection_uses_the_intersection_as_identifier():
    fields = {"airport": "KDEM", "taxiway": None, "section": None, "intersection_with": "C WITH E1",
              "status_type": "intersection_closure"}
    record = dataset.records(raw(fields, "taxiway"))[0]
    assert (record.item_id, record.status) == ("C WITH E1", "restricted")


def test_unknown_label_stops_the_run():
    with pytest.raises(KeyError):
        dataset.records(raw({"airport": "KDEM", "runway": "13", "status_type": "new"}))


def test_fr_02_runway_match_ignores_leading_zero():
    known = {"KDEM": {"6R", "24L"}}
    assert dataset.runway_known("KDEM", "06R", known)
    assert dataset.runway_known("KDEM", "ALL", known)
    assert not dataset.runway_known("KDEM", "18C", known)
    assert not dataset.runway_known("KXXX", "06R", known)


def notice(key, text, category="runway"):
    return Notice(key, category, dataset.clean(text), ())


def test_near_duplicates_link_by_spelling_and_by_template():
    base = notice("a", "A) KDEM E)RWY 13/31 CLSD DUE TO MAINT WORK IN PROGRESS")
    spelling = notice("b", "A) KDEM E)RWY 13/31 CLSD DUE TO MAINT WORK IN PROGRES")
    template = notice("c", "A) LXYZ E)RWY 09/27 CLSD DUE TO MAINT WORK IN PROGRESS")
    other = notice("d", "A) KDEM E)FUEL NOT AVAILABLE FOR VISITING AIRCRAFT")
    assert split.links([base, spelling, template, other], 0.8) == {(0, 1), (0, 2), (1, 2)}


@needs_data
def test_split_has_the_approved_sizes_and_no_near_duplicate_crosses():
    notices = dataset.load()
    saved = json.loads((ROOT / "data" / "splits.json").read_text())["splits"]
    where = {key: name for name, keys in saved.items() for key in keys}
    assert Counter(where.values()) == {"test": 1000, "validation": 349, "development": 520}
    assert set(where) == {n.key for n in notices} and sum(map(len, saved.values())) == len(notices)
    crossing = [(notices[i].key, notices[j].key) for i, j in split.links(notices, split.THRESHOLD)
                if where[notices[i].key] != where[notices[j].key]]
    assert crossing == []


@needs_data
def test_split_is_repeatable():
    notices = dataset.load()
    assert split.make(notices) == json.loads((ROOT / "data" / "splits.json").read_text())["splits"]


@needs_data
def test_split_keeps_each_type_in_proportion():
    notices = dataset.load()
    kind = {n.key: n.category for n in notices}
    total = Counter(kind.values())
    for keys in split.make(notices).values():
        for category, count in Counter(kind[k] for k in keys).items():
            assert abs(count / len(keys) - total[category] / len(notices)) < 0.03

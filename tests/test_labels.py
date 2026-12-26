"""The new test on 100 public notices: selection, sheet, labels and the freeze."""
import json

import pytest
from openpyxl import Workbook, load_workbook

from notam_checker import labeling
from notam_checker.dataset import Notice


def export(path, texts):
    book = Workbook()
    page = book.active
    page.append(["Report created for a test"])
    page.append(["Location", "NOTAM #", "Class", "NOTAM Condition or LTA subject"])
    for i, text in enumerate(texts):
        page.append(["ABC", f"01/{i:03d}", "Aerodrome", text])
    book.save(path)
    return path


def test_labels_reads_icao_text_and_finds_the_subject(tmp_path):
    texts = ["A0001/27 NOTAMN Q) KZAU/QMRLC/IV/NBO/A/000/999/ A) KORD B) 2701010000 C) 2701020000 E) ORD RWY 04L/22R CLSD",
             "A) KATL B) 2701010000 E) ATL TWY B EDGE LGT U/S F) SFC G) 100FT", "(A0002/27 NOTAMN A) KATL B) 2701010000 E) ATL AD AP WIP SN REMOVAL) CREATED: 01 Jan 2027 SOURCE: X",
             "A) KATL E) ATL OBST CRANE", "!ATL 01/001 ATL RWY 10/28 CLSD"]
    found, skipped = labeling.read_export(export(tmp_path / "a.xlsx", texts))
    assert [(n.category, n.text) for n in found] == [
        ("runway", "A) KORD E)ORD RWY 04L/22R CLSD"), ("taxiway", "A) KATL E)ATL TWY B EDGE LGT U/S"),
        ("airport", "A) KATL E)ATL AD AP WIP SN REMOVAL")]
    assert skipped == {"other subject": 1, "not in ICAO format": 1}


def many(count, kind="runway"):
    words = "ALPHA BRAVO CHARLIE DELTA ECHO FOXTROT GOLF HOTEL INDIA JULIETT KILO LIMA MIKE NOVEMBER OSCAR PAPA".split()
    return [Notice(f"{kind}:{i}", kind, f"A) K{kind[:3].upper()} E){kind} {words[i % 16]} {words[i // 16]} {words[(i * 7) % 16]} {words[(i * 3) % 16]}", ())
            for i in range(count)]


def test_labels_selection_is_random_repeatable_and_without_duplicates():
    pool = many(80) + many(80, "taxiway") + many(80, "airport")
    first, report = labeling.select(pool, [], 30)
    assert [n.key for n in first] == [n.key for n in labeling.select(list(reversed(pool)), [], 30)[0]]
    assert len(first) == 30 and {n.category for n in first} == {"runway", "taxiway", "airport"}
    again, report = labeling.select(pool, first, 30)
    assert not {n.text for n in first} & {n.text for n in again} and report["near duplicates left out"] >= 1


def test_labels_sheet_shows_only_text_and_empty_fields(tmp_path):
    path = tmp_path / "sheet.xlsx"
    labeling.write_sheet(many(2), path)
    rows = list(load_workbook(path).active.iter_rows(values_only=True))
    assert rows[0] == ("No", "Notice text", "Item", "Status", "Affected operations", "Unsure")
    assert rows[1][1] == many(2)[0].text and rows[1][2:] == (None, None, None, None)


def test_labels_are_read_and_checked(tmp_path):
    path = tmp_path / "sheet.xlsx"
    labeling.write_sheet([Notice("runway:1", "runway", "A) KORD E)ORD RWY 04L/22R CLSD", ())], path)
    book = load_workbook(path)
    page = book.active
    page["C2"], page["D2"], page["E2"] = "04L/22R", "restricted", "both"
    page.append([1, None, "10C", "information", None, "yes"])
    book.save(path)
    records, unsure = labeling.read_labels(path, {1: Notice("runway:1", "runway", "A) KORD E)ORD RWY 04L/22R CLSD", ())})
    assert [(r.item_id, r.status, r.restriction) for r in records["runway:1"]] == [
        ("04L", "restricted", "TAKEOFFS,LANDINGS"), ("22R", "restricted", "TAKEOFFS,LANDINGS"), ("10C", "information", "TAKEOFFS,LANDINGS")]
    assert unsure == {"runway:1"}
    page["D2"] = "closed"
    book.save(path)
    with pytest.raises(ValueError, match="row 2"):
        labeling.read_labels(path, {1: Notice("runway:1", "runway", "A) KORD E)X", ())})


def test_labels_the_frozen_files_have_not_changed():
    assert labeling.changed_files() == []


def test_labels_a_changed_file_stops_the_score(monkeypatch):
    monkeypatch.setattr(labeling, "changed_files", lambda: ["src/notam_checker/prompt.py"])
    with pytest.raises(SystemExit, match="prompt.py"):
        labeling.score()


def test_labels_the_score_runs_once_and_uses_the_strict_rule(tmp_path, monkeypatch):
    texts = {1: ("runway", "A) KDEM E)DEM RWY 13/31 CLSD EXC TAX"), 2: ("taxiway", "A) KDEM E)DEM TWY A CLSD"),
             3: ("airport", "A) KDEM E)DEM AD AP WIP"), 4: ("taxiway", "A) KDEM E)DEM TWY K CLSD")}
    notices = [Notice(f"{k}:{i}", k, t, ()) for i, (k, t) in texts.items()]
    labeling.write_sheet(notices, tmp_path / "sheet.xlsx")
    book = load_workbook(tmp_path / "sheet.xlsx")
    page = book.active
    for row, values in enumerate([("13/31", "restricted", "both"), ("A", "restricted", None), ("airport", "information", None),
                                  ("K", "restricted", None)], 2):
        for column, value in zip("CDE", values):
            page[f"{column}{row}"] = value
    page["F5"] = "yes"
    book.save(tmp_path / "sheet.xlsx")
    (tmp_path / "chosen.json").write_text(json.dumps([{"no": i, "key": n.key, "category": n.category, "text": n.text} for i, n in enumerate(notices, 1)]))

    def item(name, status="restricted", operations="TAKEOFFS,LANDINGS", label="none"):
        return {"airport": "KDEM", "identifier": name, "status": status, "operations": operations, "taxiway_label": label, "section": ""}
    answers = {notices[0].key: [item("13", operations="LANDINGS"), item("31")], notices[1].key: [item("A", label="taxiway_closure")] * 2,
               notices[2].key: [item("KDEM", "information")], notices[3].key: None}
    monkeypatch.setattr(labeling.bedrock, "run", lambda n, m: {
        k: {"answer": None if v is None else {"items": v}, "usage": {"input": 1, "output": 1}} for k, v in answers.items()})
    monkeypatch.setattr(labeling.pipeline, "load_reference", lambda: labeling.pipeline.Reference({"KDEM"}, {"KDEM": {"13", "31"}}))
    monkeypatch.setattr(labeling, "changed_files", lambda: [])
    monkeypatch.setattr(labeling, "FREEZE", tmp_path / "freeze.json")
    (tmp_path / "freeze.json").write_text('{"files": {}}')
    for name, file in (("SHEET", "sheet.xlsx"), ("CHOSEN", "chosen.json"), ("RESULT", "result.json")):
        monkeypatch.setattr(labeling, name, tmp_path / file)
    labeling.score()
    result = json.loads((tmp_path / "result.json").read_text())
    one, full = result["all_notices"]["one_prompt"], result["all_notices"]["pipeline"]
    assert (one["restrictions"], one["caught"], one["caught_strict"], one["missed_strict"], one["false_restrictions"]) == (4, 3, 2, 2, 0)
    assert (full["to_person"], full["missed_strict"], full["notices_to_person"]) == (4, 0, 3)  # the repeated TWY A disagrees with the rules
    assert result["without_unsure"]["one_prompt"]["restrictions"] == 3
    with pytest.raises(SystemExit, match="once"):
        labeling.score()

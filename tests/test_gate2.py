"""Gate 2: identifier checks, the confidence rule and the review path."""
import json
from pathlib import Path

from notam_checker import pipeline, scoring
from notam_checker.dataset import Notice, Record

ROOT = Path(__file__).resolve().parents[1]
KNOWN = pipeline.Reference({"KDEM"}, {"KDEM": {"13", "31", "6R", "24L"}})


def rec(item, status="restricted", kind="runway", detail="TAKEOFFS,LANDINGS", label="ltd", airport="KDEM"):
    return Record(airport, kind, item, status, detail, label)


def make(text="A) KDEM E)RWY 13/31 CLSD", kind="runway", *records):
    return Notice(f"{kind}:T1", kind, text, tuple(records))


BOTH = (rec("13"), rec("31"))


def test_fr_02_known_runway_passes_and_unknown_goes_to_review():
    assert pipeline.check(make(), BOTH, KNOWN) == []
    notice = make("A) KDEM E)RWY 18C CLSD")
    assert pipeline.check(notice, (rec("18C"),), KNOWN) == ["runway 18C is not listed for KDEM"]
    decision = pipeline.decide(notice, [(rec("18C"),)] * 3, KNOWN, ())
    assert decision.review and decision.records == (rec("18C"),)


def test_fr_02_unknown_airport_and_wrong_location():
    notice = make("A) KXYZ E)AD CLSD", "airport")
    assert pipeline.check(notice, (rec("KXYZ", kind="airport", airport="KXYZ"),), KNOWN) == ["airport KXYZ is not listed"]
    assert "airport KDEM is not the location of the notice" in pipeline.check(
        notice, (rec("KDEM", kind="airport"),), KNOWN)


def test_fr_02_identifier_must_be_in_the_text():
    assert pipeline.check(make("A) KDEM E)RWY 13 CLSD"), BOTH, KNOWN) == ["runway 31 is not in the text"]
    taxi = make("A) KDEM E)TWY A CLSD, INT OF TWY B AND C CLSD", "taxiway")
    good = (rec("A", kind="taxiway"), rec("B WITH C", kind="taxiway"))
    assert pipeline.check(taxi, good, KNOWN) == []
    assert pipeline.check(taxi, (rec("Z9", kind="taxiway"),), KNOWN) == ["taxiway Z9 is not in the text"]


def test_fr_04_failed_or_empty_answer_goes_to_review():
    assert pipeline.decide(make(), [None, BOTH, BOTH], KNOWN, ()).reasons == ("the model gave no usable answer",)
    assert pipeline.decide(make(), [(), (), ()], KNOWN, ()).reasons == ("no item was found",)


def test_fr_04_repeats_that_disagree_go_to_review_only_when_the_signal_is_on():
    runs = [BOTH, BOTH, (rec("13", "open"), rec("31"))]
    assert not pipeline.decide(make(), runs, KNOWN, ()).review
    assert pipeline.decide(make(), runs, KNOWN, ("repeats",)).reasons == ("repeated answers disagree",)
    detail = [BOTH, BOTH, (rec("13", detail="LANDINGS"), rec("31"))]
    assert not pipeline.decide(make(), detail, KNOWN, ("repeats",)).review
    assert pipeline.decide(make(), detail, KNOWN, ("detail",)).review


def test_fr_04_disagreement_with_keyword_rules():
    notice = make("A) KDEM E)RWY 13/31 OPEN")
    assert pipeline.decide(notice, [BOTH] * 3, KNOWN, ("rules",)).reasons == ("keyword rules disagree",)


def test_review_task_keeps_the_original_text():
    decision = pipeline.decide(make(), [()] * 3, KNOWN, ())
    assert decision.key == "runway:T1" and decision.text == "A) KDEM E)RWY 13/31 CLSD"


def test_ac_01_three_outcomes_add_up():
    a, b, c = (Notice(f"runway:{i}", "runway", "", (rec("13"),)) for i in "abc")
    predictions = {"runway:a": (rec("13"),), "runway:b": (), "runway:c": ()}
    result = scoring.score([a, b, c], predictions, review={"runway:b"})["all"]
    assert (result["restrictions_caught"], result["restrictions_to_person"], result["restrictions_missed"]) == (1, 1, 1)
    assert result["notices_to_person"] == 1


def test_signal_choice_takes_fewest_misses_within_the_limit():
    options = [{"signals": ["a"], "missed": 1, "share": 0.40}, {"signals": ["b"], "missed": 3, "share": 0.20},
               {"signals": ["c"], "missed": 3, "share": 0.10}, {"signals": [], "missed": 9, "share": 0.02}]
    assert pipeline.choose(options)["signals"] == ["c"]


def test_ac_01_every_silent_miss_is_listed_with_its_number():
    result = json.loads((ROOT / "reports" / "gate2.json").read_text())
    scores = result["methods"]["pipeline"]["scores"]["all"]
    assert sum(len(m["items"]) for m in result["missed_silently"]) == scores["restrictions_missed"]
    assert scores["restrictions_caught"] + scores["restrictions_to_person"] + scores["restrictions_missed"] == scores["restrictions"]
    report = (ROOT / "reports" / "gate2.md").read_text()
    assert all(m["notice"].split(":")[1] in report for m in result["missed_silently"])
    assert not any("text" in m for m in result["missed_silently"]) and "Text:" not in report  # Knots notices are not republished.


def test_ac_01_strict_score_needs_every_affected_operation():
    notice = make("A) KDEM E)RWY 13/31 CLSD EXC TAX", "runway", *BOTH)
    answer = (rec("13", detail="LANDINGS"), rec("31"))
    row = scoring.tally(notice, answer)
    assert (row["caught"], row["caught_strict"]) == (2, 1)
    assert scoring.tally(notice, answer, review=True)["caught_strict"] == 0


def test_ac_01_readme_and_video_show_both_shares():
    for name in ("README.md", "video/script.json"):
        text = (ROOT / name).read_text().lower()
        assert "closures" not in text
        for line in text.replace("\\n", "\n").splitlines():
            if "missed silently" in line:
                assert "to a person" in line

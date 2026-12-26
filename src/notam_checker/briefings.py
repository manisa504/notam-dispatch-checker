"""Gate 3.

python -m notam_checker.briefings matcher  scores the matcher with correct records
python -m notam_checker.briefings full     scores the full pipeline, before and after the checks added at this gate
"""
import json
import sys

from . import baseline, bedrock, explain, matching, pipeline, prompt, rules, scoring
from .dataset import ROOT, Notice, Record

MODEL = "haiku-4.5"


def entries(scenario, records, reasons):
    return [matching.Entry(n["key"], n["text"], n["start"], n["end"], tuple(records[n["key"]]), tuple(reasons[n["key"]]))
            for n in scenario["notices"]]


def compare(scenarios, records, reasons):
    """Compare each briefing with the hand written levels."""
    result = []
    for s in scenarios:
        items = matching.brief(s["plan"], entries(s, records, reasons))
        got = {i.key: i.level for i in items}
        row = {"id": s["id"], "notices": len(s["notices"]), "shown": len(items), "exact": False,
               "missed": [], "to_person": [], "false_alarms": [], "unneeded_reviews": [], "wrong_level": []}
        for n in s["notices"]:
            key, want, have = n["key"], n["expected"], got.get(n["key"])
            if want == have:
                continue
            if want and have is None:
                row["missed"].append(key)
            elif want and have == "undecided":
                row["to_person"].append(key)
            elif want:
                row["wrong_level"].append([key, want, have])
            else:
                row["unneeded_reviews" if have == "undecided" else "false_alarms"].append(key)
        row["exact"] = [i.key for i in items] == s["expected_order"] and not row["to_person"] and not row["wrong_level"]
        row["items"] = items
        result.append(row)
    return result


def totals(scenarios, rows):
    want = [n for s in scenarios for n in s["notices"] if n["expected"]]
    count = lambda name: sum(len(r[name]) for r in rows)  # noqa: E731
    critical = {n["key"] for n in want if n["expected"] == "critical"}
    return {
        "scenarios": len(rows), "notices": sum(r["notices"] for r in rows), "notices_shown": sum(r["shown"] for r in rows),
        "exact_briefings": sum(r["exact"] for r in rows), "notices_that_affect_a_flight": len(want),
        "shown_at_the_correct_level": len(want) - count("missed") - count("to_person") - count("wrong_level"),
        "sent_to_a_person": count("to_person"), "wrong_level": count("wrong_level"), "missed_silently": count("missed"),
        "critical_notices": len(critical),
        "critical_missed_silently": sum(k in critical for r in rows for k in r["missed"]),
        "critical_shown_too_low": sum(w[1] == "critical" for r in rows for w in r["wrong_level"]),
        "false_alarms": count("false_alarms"), "unneeded_reviews": count("unneeded_reviews"),
        "false_alarms_per_briefing": round(count("false_alarms") / len(rows), 2),
    }


def notices(scenarios):
    return [Notice(n["key"], n["subject"], n["text"], tuple(Record(**r) for r in n["records"])) for s in scenarios for n in s["notices"]]


def correct_records(scenarios):
    """The matcher alone: correct records, with the same identifier checks as the pipeline."""
    reference, every = pipeline.load_reference(), notices(scenarios)
    reasons = {n.key: pipeline.check(n, n.records, reference) if n.records else ["no item was found"] for n in every}
    # A range such as E5 THRU E10 is written out by hand in the correct records, so its middle names are not in the text.
    reasons = {k: [x for x in v if not (x.startswith("taxiway") and x.endswith("not in the text"))] for k, v in reasons.items()}
    return {n.key: n.records for n in every}, reasons


def extracted(scenarios):
    rule = json.loads((ROOT / "specs" / "confidence_rule.json").read_text())
    every, reference = notices(scenarios), pipeline.load_reference()
    answers = bedrock.run(every, MODEL)
    decisions = {}
    for n in every:
        answer = answers[n.key]["answer"]
        decisions[n.key] = pipeline.decide(n, [None if answer is None else prompt.to_records(answer, n.category)], reference, rule["signals"])
    return {k: d.records for k, d in decisions.items()}, {k: d.reasons for k, d in decisions.items()}, answers


def with_doubts(every, records, reasons):
    records = {n.key: pipeline.expand(n, records[n.key]) for n in every}
    return records, {n.key: (*reasons[n.key], *pipeline.doubts(n, records[n.key])) for n in every}


def validation_effect():
    """What the added checks cost and find on validation notices. The test split is not used."""
    every, reference = baseline.split("validation"), pipeline.load_reference()
    answers = bedrock.run(every, MODEL)
    decided = {n.key: pipeline.decide(n, [prompt.to_records(answers[n.key]["answer"], n.category)
                                          if answers[n.key]["answer"] else None], reference, ["rules"]) for n in every}
    old = {k: d.records for k, d in decided.items()}
    new, _ = with_doubts(every, old, {n.key: () for n in every})
    first = {k for k, d in decided.items() if d.reasons}
    fired = {n.key: pipeline.doubts(n, new[n.key]) for n in every}

    def outcome(records, review):
        rows = [scoring.tally(n, records[n.key], n.key in review) for n in every]
        total, person, strict = (sum(r[k] for r in rows) for k in ("restrictions", "to_person", "caught_strict"))
        return {"notices_to_person": len(review), "share_of_notices_to_person": round(len(review) / len(every), 4),
                "restrictions": total, "restrictions_to_person": person,
                "missed_silently": sum(len(r["missed_items"]) for r in rows), "missed_silently_strict": total - person - strict}

    checks = {}
    for reason in dict.fromkeys(r for rs in fired.values() for r in rs):
        hits = {k for k, rs in fired.items() if reason in rs}
        checks[reason] = {"notices": len(hits), "not_already_sent": len(hits - first)}
    return {"notices": len(every), "confidence_rule": outcome(old, first),
            "with_operation_check": outcome(old, first | {k for k, rs in fired.items() if "the affected operation is uncertain" in rs}),
            "with_all_checks": outcome(new, first | {k for k, rs in fired.items() if rs}), "checks": checks}


def public(rows):
    return [{k: v for k, v in r.items() if k != "items"} for r in rows]


def matcher():
    scenarios = matching.load_scenarios()
    rows = compare(scenarios, *correct_records(scenarios))
    print(json.dumps(totals(scenarios, rows), indent=1))
    for r in public(rows):
        if not r["exact"]:
            print(r)
    return scenarios, rows


def full():
    scenarios, alone = matcher()
    records, reasons, answers = extracted(scenarios)
    rows = compare(scenarios, records, reasons)
    every = notices(scenarios)
    keyword = compare(scenarios, {n.key: rules.extract(n) for n in every}, {n.key: () for n in every})
    single = compare(scenarios, records, {n.key: () for n in every})
    texts = {n["key"]: n["text"] for s in scenarios for n in s["notices"]}
    final = compare(scenarios, *with_doubts(every, records, reasons))
    cost = {"extraction_usd": round(bedrock.cost(answers.values(), MODEL), 2)}
    report = {
        "gate": 3, "scenarios": len(rows), "passed": len(rows) == 50, "answers_confirmed_by_manisha": False,
        "matcher_with_correct_records": totals(scenarios, alone), "keyword_rules": totals(scenarios, keyword),
        "one_prompt": totals(scenarios, single), "full_pipeline": totals(scenarios, rows),
        "full_pipeline_with_added_checks": totals(scenarios, final), "added_checks_on_validation": validation_effect(),
        "cost": cost,
        "problems": [{**r, "texts": {k: texts[k] for k in [*r["missed"], *r["false_alarms"], *r["to_person"], *r["unneeded_reviews"],
                                                          *(w[0] for w in r["wrong_level"])]}} for r in public(rows) if not r["exact"]],
        "problems_after_added_checks": [r for r in public(final) if not r["exact"]],
        "briefings": [{"id": s["id"], "flight": s["flight"], "items": [
            {"key": i.key, "level": i.level, "role": i.role, "text": i.text, "reasons": list(i.reasons),
             "explanation": explain.fixed(i, s["plan"])} for i in r["items"]]} for s, r in zip(scenarios, final)],
    }
    (ROOT / "reports" / "gate3.json").write_text(json.dumps(report, indent=2) + "\n")
    for name in ("keyword_rules", "one_prompt", "full_pipeline", "full_pipeline_with_added_checks",
                 "added_checks_on_validation", "cost"):
        print(name, json.dumps(report[name]))
    for r in report["problems_after_added_checks"]:
        print(r)


if __name__ == "__main__":
    {"matcher": matcher, "full": full}[sys.argv[1]]()

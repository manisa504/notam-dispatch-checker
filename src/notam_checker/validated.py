"""Gate 2.

python -m notam_checker.validated tune   chooses the confidence rule on validation notices
python -m notam_checker.validated test   scores the test split once and writes the frozen result
python -m notam_checker.validated extra  adds intervals and times from the saved answers, without changing the frozen result
"""
import json
import sys
from collections import Counter
from itertools import combinations

from . import baseline, bedrock, dataset, pipeline, prompt, rules, scoring

MODEL = "haiku-4.5"
REPEATS = 3
RULE_FILE = dataset.ROOT / "specs" / "confidence_rule.json"
RESULT = dataset.ROOT / "reports" / "gate2.json"


def collect(notices, count=REPEATS):
    answers = [bedrock.run(notices, MODEL, i) for i in range(count)]
    runs = {n.key: [None if a[n.key]["answer"] is None else prompt.to_records(a[n.key]["answer"], n.category)
                    for a in answers] for n in notices}
    return runs, answers


def apply(notices, runs, signals, reference):
    decisions = {n.key: pipeline.decide(n, runs[n.key], reference, signals) for n in notices}
    review = {k for k, d in decisions.items() if d.review}
    return decisions, scoring.score(notices, {k: d.records for k, d in decisions.items()}, review)


def tune():
    if RESULT.exists():
        raise SystemExit("The test result is frozen, so the rule may not change.")
    notices, reference = baseline.split("validation"), pipeline.load_reference()
    runs, answers = collect(notices)
    options = []
    for size in range(len(pipeline.SIGNALS) + 1):
        for signals in combinations(pipeline.SIGNALS, size):
            _, scores = apply(notices, runs, signals, reference)
            s = scores["all"]
            options.append({"signals": list(signals), "missed": s["restrictions_missed"],
                            "caught": s["restrictions_caught"], "to_person": s["restrictions_to_person"],
                            "share": s["share_of_notices_to_person"], "false_restrictions": s["false_restrictions"]})
    best = pipeline.choose(options)
    RULE_FILE.write_text(json.dumps({
        "chosen_on": "validation", "model": bedrock.MODELS[MODEL]["id"], "prompt_version": prompt.VERSION,
        "repeats": REPEATS, "repeat_temperature": bedrock.REPEAT_TEMPERATURE, "review_limit": pipeline.REVIEW_LIMIT,
        "signals": best["signals"], "options": options}, indent=2) + "\n")
    for o in options:
        print("*" if o is best else " ", o)
    print("cost", round(sum(bedrock.cost(a.values(), MODEL) for a in answers), 2))


def test():
    if RESULT.exists():
        raise SystemExit("reports/gate2.json exists. The test split is scored once and the result is frozen.")
    rule = json.loads(RULE_FILE.read_text())
    if rule["prompt_version"] != prompt.VERSION:
        raise SystemExit("The prompt changed after the confidence rule was chosen.")
    notices, reference = baseline.split("test"), pipeline.load_reference()
    by_key = {n.key: n for n in notices}
    # Repeats cost money, so they run only when the chosen rule uses them.
    needed = REPEATS if {"repeats", "detail"} & set(rule["signals"]) else 1
    runs, answers = collect(notices, needed)
    keyword = {n.key: rules.extract(n) for n in notices}
    single = {k: r[0] or () for k, r in runs.items()}
    decisions, piped = apply(notices, runs, rule["signals"], reference)
    review = {k for k, d in decisions.items() if d.review}
    costs = [bedrock.cost(a.values(), MODEL) for a in answers]
    missed = []
    for n in notices:
        items = scoring.tally(n, decisions[n.key].records, n.key in review)["missed_items"]
        if items:
            missed.append({"notice": n.key, "items": items, "returned": [
                [r.item_id, r.status] for r in decisions[n.key].records]})
    report = {
        "gate": 2, "split": "test", "notices": len(notices), "frozen": True, "rule": rule["signals"],
        "passed": len(missed) > 0 or piped["all"]["restrictions_missed"] == 0,
        "methods": {
            "rules": {"scores": scoring.score(notices, keyword), "cost_usd_per_1000_notices": 0},
            "one_prompt": {"scores": scoring.score(notices, single),
                           "failed_answers": sum(r[0] is None for r in runs.values()),
                           "cost_usd_per_1000_notices": round(1000 * costs[0] / len(notices), 2)},
            "pipeline": {"scores": piped, "cost_usd_per_1000_notices": round(1000 * sum(costs) / len(notices), 2)},
        },
        "review_reasons": dict(Counter(
            "identifier check" if r.split()[0] in ("airport", "runway", "taxiway") else r
            for d in decisions.values() for r in set(
                "runway" if x.split()[0] in ("airport", "runway", "taxiway") else x for x in d.reasons)).most_common()),
        "reviewed_notices_with_correct_answer": sum(
            scoring.tally(by_key[k], decisions[k].records)["perfect"] for k in review),
        "missed_silently": missed,
        "common_errors": baseline.common_errors(notices, single),
        "cost_usd": round(sum(costs), 2),
    }
    RESULT.write_text(json.dumps(report, indent=2) + "\n")
    for name, m in report["methods"].items():
        print("\n##", name, m["cost_usd_per_1000_notices"])
        for kind, s in m["scores"].items():
            print(" ", kind, s)
    print(report["review_reasons"], len(missed), report["cost_usd"])


def extra():
    """Describe the frozen run in more detail. It reads saved answers and chooses nothing."""
    frozen = json.loads(RESULT.read_text())
    notices, reference = baseline.split("test"), pipeline.load_reference()
    runs, answers = collect(notices, 1)
    decisions, piped = apply(notices, runs, frozen["rule"], reference)
    if piped != frozen["methods"]["pipeline"]["scores"]:
        raise SystemExit("The saved answers no longer reproduce the frozen result.")
    predictions = {
        "rules": ({n.key: rules.extract(n) for n in notices}, set()),
        "one_prompt": ({k: r[0] or () for k, r in runs.items()}, set()),
        "pipeline": ({k: d.records for k, d in decisions.items()}, {k for k, d in decisions.items() if d.review}),
    }
    result = {"source": "reports/gate2.json", "silent_misses": {}, "strict": {}}
    for name, (records, review) in predictions.items():
        rows = [scoring.tally(n, tuple(records[n.key]), n.key in review) for n in notices]
        rows = [{**r, "missed": len(r["missed_items"])} for r in rows]
        missed, total = sum(r["missed"] for r in rows), sum(r["restrictions"] for r in rows)
        result["silent_misses"][name] = {
            "items": missed, "notices": sum(r["missed"] > 0 for r in rows), "share": round(missed / total, 4),
            "interval": scoring.interval(rows, "missed", "restrictions")}
        person = sum(r["to_person"] for r in rows)
        strict = [{**r, "missed": r["restrictions"] - r["caught_strict"] - r["to_person"]} for r in rows]
        lost = sum(r["missed"] for r in strict)
        result["strict"][name] = {
            "caught": sum(r["caught_strict"] for r in rows), "to_person": person, "missed": lost,
            "wrong_operation": sum(r["caught"] - r["caught_strict"] for r in rows),
            "missing_operation": sum(
                bool(scoring.restriction_value(g) - scoring.restriction_value(answer[j]))
                for n in notices if n.category != "taxiway" and n.key not in review for answer in [tuple(records[n.key])]
                for i, j in scoring.pair(n.records, answer).items() for g in [n.records[i]]
                if g.status == answer[j].status == "restricted"),
            "share_missed": round(lost / total, 4), "interval": scoring.interval(strict, "missed", "restrictions"),
            "share_to_person": round(person / total, 4)}
    (dataset.ROOT / "reports" / "gate2_extra.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    {"tune": tune, "test": test, "extra": extra}[sys.argv[1]]()

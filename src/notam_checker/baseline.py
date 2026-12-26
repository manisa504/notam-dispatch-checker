"""Gate 1: score the keyword rules and one prompt. Run: python -m notam_checker.baseline"""
import json
from collections import Counter, defaultdict

from . import bedrock, dataset, prompt, rules, scoring


def errors(notice, predicted):
    """Name each difference between the labels and the answer."""
    kind, matched, found = notice.category, scoring.pair(notice.records, predicted), []
    for i, gold in enumerate(notice.records):
        if i not in matched:
            found.append((f"{kind}: item not returned", gold.item_id))
            continue
        answer = predicted[matched[i]]
        if gold.status != answer.status:
            found.append((f"{kind}: status {gold.status} read as {answer.status}", gold.item_id))
        if scoring.restriction_value(gold) != scoring.restriction_value(answer):
            if kind != "taxiway":
                name = "wrong operations"
            else:
                name = "wrong taxiway label" if gold.label != answer.label else "different section text"
            found.append((f"{kind}: {name}", gold.item_id))
    extra = set(range(len(predicted))) - set(matched.values())
    return found + [(f"{kind}: item added", predicted[j].item_id) for j in sorted(extra)]


def common_errors(notices, predictions, top=10):
    counts, examples = Counter(), defaultdict(list)
    for n in notices:
        for name, item in errors(n, predictions.get(n.key, ())):
            counts[name] += 1
            if len(examples[name]) < 3 and n.key not in {e["notice"] for e in examples[name]}:
                examples[name].append({"notice": n.key, "item": item})
    return [{"error": name, "count": count, "examples": examples[name]} for name, count in counts.most_common(top)]


def middle(values, share):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * share))]


def split(name):
    keys = set(json.loads((dataset.ROOT / "data" / "splits.json").read_text())["splits"][name])
    return [n for n in dataset.load() if n.key in keys]


def model_predictions(notices, answers):
    return {n.key: prompt.to_records(answers[n.key]["answer"], n.category) for n in notices if answers[n.key]["answer"]}


def main():
    notices = split("validation")
    keyword = {n.key: rules.extract(n) for n in notices}
    methods = {"rules": {"scores": scoring.score(notices, keyword), "common_errors": common_errors(notices, keyword)}}
    for model in bedrock.MODELS:
        answers = bedrock.run(notices, model)
        rows, predictions = list(answers.values()), model_predictions(notices, answers)
        dollars = bedrock.cost(rows, model)
        methods[model] = {
            "model_id": bedrock.MODELS[model]["id"],
            "scores": scoring.score(notices, predictions),
            "failed_answers": dict(Counter(r["error"] for r in rows if r["error"])),
            "cost_usd": round(dollars, 4),
            "cost_usd_per_1000_notices": round(1000 * dollars / len(notices), 2),
            "seconds_median": middle([r["seconds"] for r in rows], 0.5),
            "seconds_95th_percentile": middle([r["seconds"] for r in rows], 0.95),
            "common_errors": common_errors(notices, predictions),
        }
    report = {"gate": 1, "split": "validation", "notices": len(notices), "prompt_version": prompt.VERSION,
              "passed": all(m["scores"] and m["common_errors"] for m in methods.values()), "methods": methods}
    (dataset.ROOT / "reports" / "gate1.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, method in methods.items():
        print("\n##", name, {k: v for k, v in method.items() if k not in ("scores", "common_errors")})
        for kind, s in method["scores"].items():
            print(f"  {kind:8}", {k: s[k] for k in ("items", "exact_match", "restriction_recall", "restriction_recall_interval",
                                                    "restrictions_missed", "false_restrictions", "notices_fully_correct")})
        for e in method["common_errors"]:
            print("    ", e["count"], e["error"], [x["notice"] for x in e["examples"]])


if __name__ == "__main__":
    main()

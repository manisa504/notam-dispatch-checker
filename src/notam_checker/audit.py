"""Gate 0 data audit. Run: python -m notam_checker.audit"""
import hashlib
import json
import re
import subprocess
from collections import Counter, defaultdict

from . import dataset, split

MAIN_FILES = ("airport", "airway", "area", "light", "navigation", "procedure", "runway", "stand", "standard", "taxiway")
CLOSURE = re.compile(r"\bCLSD\b|\bCLOSED\b|\bCLOSURE\b")
CANCELLED = re.compile(r"\bCNL\b|CANCEL|SUSPENDED")
TIME = re.compile(r"\b\d{4}-\d{4}\b|\b\d{1,2} ?(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def file_summary(name):
    raws = dataset.load_raw(name)
    rows = [row for raw in raws for row in dataset.label_rows(raw)]
    fields = sorted({field for row in rows for field in row})
    return {
        "notices": len(raws),
        "without_chinese": sum(not dataset.CHINESE.search(raw["raw_text"]) for raw in raws),
        "labeled_items": len(rows),
        "repeated_ids": len(raws) - len({raw["id"] for raw in raws}),
        "missing_by_field": {f: sum(row.get(f) in (None, "") for row in rows) for f in fields},
    }


def group_summary(notices, pairs):
    sizes = sorted((len(g) for g in split.groups(len(notices), pairs)), reverse=True)
    return {
        "linked_pairs": len(pairs),
        "groups": len(sizes),
        "notices_in_shared_groups": sum(s for s in sizes if s > 1),
        "largest_groups": sizes[:5],
    }


def label_checks(notices):
    airports, runways = dataset.load_airports(), dataset.load_runways()
    unknown_airports, unknown_runways = set(), defaultdict(set)
    by_text, conflicts = {}, []
    for n in notices:
        for r in n.records:
            if r.airport not in airports:
                unknown_airports.add(r.airport)
            if r.item_type == "runway" and not dataset.runway_known(r.airport, r.item_id, runways):
                unknown_runways[r.airport].add(r.item_id)
        labels = {(r.airport, r.item_id, r.status) for r in n.records}
        first = by_text.setdefault((n.category, n.text), (n.key, labels))
        if first[1] != labels:
            conflicts.append([first[0], n.key])
    restricted = [n for n in notices if any(r.status == "restricted" for r in n.records)]
    judged = [n for n in restricted if n.category != "taxiway"]
    return {
        "items_without_identifier": sum(r.item_id is None for n in notices for r in n.records),
        "airports_not_in_ourairports": sorted(unknown_airports),
        "runways_not_in_ourairports": {a: sorted(v) for a, v in sorted(unknown_runways.items())},
        "runway_items_not_in_ourairports": sum(
            r.item_type == "runway" and r.item_id in unknown_runways.get(r.airport, ()) for n in notices for r in n.records),
        "airport_code_missing_from_text": [n.key for n in notices if any(r.airport not in n.text for r in n.records)],
        "same_text_with_different_labels": conflicts,
        "restricted_runway_and_airport_notices": len(judged),
        "restricted_without_a_closure_word": sum(not CLOSURE.search(n.text.upper()) for n in judged),
        "restricted_with_a_cancellation_word": [n.key for n in judged if CANCELLED.search(n.text.upper())],
        "text_mentions_date_or_hours": sum(bool(TIME.search(n.text.upper())) for n in notices),
    }


def split_summary(notices, splits):
    by_key = {n.key: n for n in notices}
    return {
        name: {
            "notices": len(keys),
            "by_type": dict(sorted(Counter(by_key[k].category for k in keys).items())),
            "restricted_items_by_type": dict(sorted(Counter(
                r.item_type for k in keys for r in by_key[k].records if r.status == "restricted").items())),
        }
        for name, keys in splits.items()
    }


def main():
    notices = dataset.load()
    pairs = split.links(notices, split.THRESHOLD)
    splits = split.make(notices, pairs)
    where = {key: name for name, keys in splits.items() for key in keys}
    crossing = {
        str(t): sum(where[notices[i].key] != where[notices[j].key] for i, j in p)
        for t, p in ((0.7, split.links(notices, 0.7)), (split.THRESHOLD, pairs))
    }
    files = {name: file_summary(name) for name in MAIN_FILES}
    sources = {f"knots/{n}.json": dataset.KNOTS / f"{n}.json" for n in MAIN_FILES}
    sources |= {n: dataset.RAW / n for n in ("airports.csv", "runways.csv")}
    commit = subprocess.run(["git", "-C", str(dataset.RAW / "knots"), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
    report = {
        "gate": 0,
        "passed": crossing[str(split.THRESHOLD)] == 0,
        "knots_commit": commit,
        "sha256": {name: sha256(path) for name, path in sources.items()},
        "all_files": {"notices": sum(f["notices"] for f in files.values()),
                      "without_chinese": sum(f["without_chinese"] for f in files.values())},
        "files": files,
        "working_set": {
            "types": list(dataset.TYPES),
            "notices": len(notices),
            "items": sum(len(n.records) for n in notices),
            "original_labels": {t: dict(Counter(r.label for n in notices if n.category == t for r in n.records).most_common())
                                for t in dataset.TYPES},
            "exact_duplicate_notices": len(notices) - len({n.text for n in notices}),
        },
        "near_duplicates": {str(t): group_summary(notices, pairs if t == split.THRESHOLD else split.links(notices, t))
                            for t in (0.7, 0.8, 0.9)},
        "label_checks": label_checks(notices),
        "splits": split_summary(notices, splits),
        "linked_pairs_that_cross_splits": crossing,
    }
    (dataset.ROOT / "reports" / "gate0.json").write_text(json.dumps(report, indent=2) + "\n")
    (dataset.ROOT / "data" / "splits.json").write_text(json.dumps(
        {"seed": split.SEED, "threshold": split.THRESHOLD, "splits": splits}, indent=1) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k not in ("sha256", "files")}, indent=1))


if __name__ == "__main__":
    main()

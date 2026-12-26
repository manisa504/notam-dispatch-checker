"""A new test on 100 public notices that nobody has used. labels/README.md describes the steps.

python -m notam_checker.labeling airports        draws the airports for the download
python -m notam_checker.labeling sheet FILE...   selects 100 notices and writes the empty sheet
python -m notam_checker.labeling freeze          records the frozen files, once
python -m notam_checker.labeling score           scores the three methods once, after the labels are back
"""
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.datavalidation import DataValidation

from . import bedrock, dataset, pipeline, prompt, rules, scoring, split
from .dataset import ROOT, Notice, Record

SEED = 20260101
COUNT = 100
SHARES = {"runway": 0.40, "taxiway": 0.35, "airport": 0.25}
MODEL = "haiku-4.5"
FREEZE = ROOT / "specs" / "freeze.json"
RESULT = ROOT / "reports" / "fresh_test.json"
MANIFEST = ROOT / "labels" / "manifest.json"
WORK = ROOT / "data" / "prepared" / "labels"
SHEET, CHOSEN = WORK / "labeling_sheet.xlsx", WORK / "selected.json"
FROZEN = [f"src/notam_checker/{name}.py" for name in (
    "bedrock", "dataset", "explain", "labeling", "matching", "pipeline", "prompt", "rules", "scoring", "split")] + ["specs/confidence_rule.json"]
REFERENCE = ["data/raw/airports.csv", "data/raw/runways.csv"]
HEADER = ["No", "Notice text", "Item", "Status", "Affected operations", "Unsure"]
STATUS = {"restricted": "ltd", "open": "open", "information": "tips"}
OPERATIONS = {"both": "TAKEOFFS,LANDINGS", "takeoffs": "TAKEOFFS", "landings": "LANDINGS", "": "TAKEOFFS,LANDINGS"}
Q_SUBJECT = {"MR": "runway", "MX": "taxiway", "FA": "airport"}
FIRST_WORD = re.compile(r"^(?:[A-Z0-9]{3,4} )?(RWY|TWY|AD|AP|AERODROME|AIRPORT)\b")
WORD_SUBJECT = {"RWY": "runway", "TWY": "taxiway"}


def airports():
    """20 large and 20 medium US airports with scheduled flights, drawn with a fixed seed."""
    with open(dataset.RAW / "airports.csv", encoding="utf-8") as handle:
        rows = [r for r in csv.DictReader(handle) if r["iso_country"] == "US" and r["scheduled_service"] in ("yes", "1")
                and re.fullmatch(r"K[A-Z]{3}", r["ident"])]
    rng, chosen = random.Random(SEED), []
    for size in ("large_airport", "medium_airport"):
        chosen += rng.sample(sorted(r["ident"] for r in rows if r["type"] == size), 20)
    return sorted(chosen)


def parse(text):
    """Return the short text that every method reads, and the subject. The subject comes from the Q code or the first word."""
    text = dataset.clean(str(text))
    match = re.search(r"\bA\)\s*([A-Z]{4})\b.*?\bE\)\s*(.+?)(?=\s+[FG]\)\s|\s+(?:CREATED|SOURCE):|$)", text)
    if not match:
        return None, "not in ICAO format"
    body = match[2].strip()
    if body.endswith(")") and body.count(")") > body.count("("):
        body = body[:-1].strip()
    code = re.search(r"/Q([A-Z]{2})[A-Z]{2}/", text)
    word = FIRST_WORD.match(body)
    kind = Q_SUBJECT.get(code[1]) if code else word and WORD_SUBJECT.get(word[1], "airport")
    return (f"A) {match[1]} E){body}", kind) if kind else (None, "other subject")


def read_export(path):
    """Read one Excel export. The column with the full text has a header that starts with NOTAM Condition."""
    rows = [list(r) for r in load_workbook(path, read_only=True).active.iter_rows(values_only=True)]
    head = next((i for i, r in enumerate(rows) if any(str(c or "").startswith("NOTAM Condition") for c in r)), None)
    if head is None:
        raise ValueError(f"{path} has no column named NOTAM Condition.")
    names = [str(c or "") for c in rows[head]]
    column = next(i for i, c in enumerate(names) if c.startswith("NOTAM Condition"))
    number, place = names.index("NOTAM #"), names.index("Location")
    found, skipped = {}, Counter()
    for row in rows[head + 1:]:
        if len(row) <= column or not row[column]:
            continue
        text, kind = parse(row[column])
        if text is None:
            skipped[kind] += 1
        else:
            key = f"{kind}:{row[place]}-{row[number]}"
            found[key] = Notice(key, kind, text, ())
    return list(found.values()), dict(skipped)


def select(pool, used, count=COUNT):
    """Shuffle with a fixed seed and walk the list. Leave out near duplicates of used and of chosen notices."""
    order = sorted(pool, key=lambda n: (n.text, n.key))
    random.Random(SEED).shuffle(order)

    def shapes(n):
        text = n.text.upper()
        return split.shingles(text), split.shingles(split.mask(text))

    seen, unique, near = [shapes(n) for n in used], [], 0
    for n in order:
        mine = shapes(n)
        if any(split._similar(a, b, split.THRESHOLD) for other in seen for a, b in zip(mine, other)):
            near += 1
            continue
        seen.append(mine)
        unique.append(n)
    quota = {k: round(v * count) for k, v in SHARES.items()}
    chosen = []
    for n in unique:
        if quota[n.category] > 0:
            quota[n.category] -= 1
            chosen.append(n)
    rest = [n for n in unique if n not in chosen]
    chosen += rest[:count - len(chosen)]
    chosen.sort(key=order.index)
    return chosen, {"in the export": len(pool), "near duplicates left out": near, "available": len(unique),
                    "chosen": dict(Counter(n.category for n in chosen))}


def write_sheet(notices, path):
    book = Workbook()
    page = book.active
    page.title = "Labels"
    page.append(HEADER)
    for i, n in enumerate(notices, 1):
        page.append([i, n.text])
    for cell in page[1]:
        cell.font = Font(bold=True)
    for column, width in zip("ABCDEF", (6, 90, 26, 14, 20, 10)):
        page.column_dimensions[column].width = width
    for row in page.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for column, choices in (("D", STATUS), ("E", ("both", "takeoffs", "landings")), ("F", ("yes",))):
        rule = DataValidation(type="list", formula1=f'"{",".join(choices)}"', allow_blank=True)
        page.add_data_validation(rule)
        rule.add(f"{column}2:{column}1000")
    page.freeze_panes = "A2"
    path.parent.mkdir(parents=True, exist_ok=True)
    book.save(path)


def used_notices():
    """Every notice of the three types in Knots, including those with Chinese text, and the invented scenarios."""
    old = [Notice(f"{t}:{r['id']}", t, dataset.clean(r["raw_text"]), ()) for t in dataset.TYPES for r in dataset.load_raw(t)]
    made = json.loads((ROOT / "data" / "scenarios.json").read_text())["scenarios"]
    return old + [Notice(n["key"], n["subject"], n["text"], ()) for s in made for n in s["notices"]]


def sheet(paths):
    if CHOSEN.exists():
        raise SystemExit("The 100 notices are already chosen. A second draw is not allowed.")
    pool, skipped, files = {}, Counter(), []
    for path in map(Path, paths):
        found, left = read_export(path)
        pool |= {n.key: n for n in found}
        skipped.update(left)
        files.append({"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    chosen, report = select(list(pool.values()), used_notices())
    if len(chosen) < COUNT:
        raise SystemExit(f"Only {len(chosen)} notices remain after the rules. Download more airports. {report} {dict(skipped)}")
    write_sheet(chosen, SHEET)
    CHOSEN.write_text(json.dumps([{"no": i, "key": n.key, "category": n.category, "text": n.text} for i, n in enumerate(chosen, 1)], indent=1))
    MANIFEST.write_text(json.dumps({
        "source": "FAA NOTAM Search, Excel export", "prepared_on": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "files": files,
        "airports": airports(), "seed": SEED, "left_out": dict(skipped), **report, "notices": [n.key for n in chosen]}, indent=2) + "\n")
    print(report, dict(skipped), SHEET)


def read_labels(path, notices):
    """Turn the filled sheet into records. An invalid row stops the run and names the row."""
    records, unsure = {n.key: [] for n in notices.values()}, set()
    for i, row in enumerate(load_workbook(path).active.iter_rows(min_row=2, max_col=6, values_only=True), 2):
        number, _, items, status, operations, doubt = row
        if number is None and not any(row):
            continue
        status, operations = str(status or "").strip().lower(), str(operations or "").strip().lower()
        if number not in notices or not items or status not in STATUS or operations not in OPERATIONS:
            raise ValueError(f"The label in row {i} is not complete or not valid.")
        n = notices[number]
        if str(doubt or "").strip():
            unsure.add(n.key)
        separator = r"\s*[,/]\s*" if n.category == "runway" else r"\s*,\s*"
        # An airport notice has one item, the airport itself, so the location is used whatever the cell says.
        names = [rules.airport_of(n.text)] if n.category == "airport" else re.split(separator, str(items).strip().upper())
        for name in filter(None, names):
            detail = "taxiway_closure" if n.category == "taxiway" else OPERATIONS[operations]
            records[n.key].append(Record(rules.airport_of(n.text), n.category, name, status, detail, STATUS[status]))
    empty = [k for k, r in records.items() if not r]
    if empty:
        raise ValueError(f"{len(empty)} notices have no label, for example {empty[0]}.")
    return {k: tuple(r) for k, r in records.items()}, unsure


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def freeze():
    if FREEZE.exists():
        raise SystemExit("The code is already frozen.")
    FREEZE.write_text(json.dumps({
        "frozen_on": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "prompt_version": prompt.VERSION, "model": bedrock.MODELS[MODEL]["id"],
        "files": {name: digest(name) for name in FROZEN}, "reference_data": {name: digest(name) for name in REFERENCE}}, indent=2) + "\n")


def changed_files():
    saved = json.loads(FREEZE.read_text())
    wanted = saved["files"] | {k: v for k, v in saved["reference_data"].items() if (ROOT / k).exists()}
    return [name for name, value in wanted.items() if digest(name) != value]


def merge(records):
    """The guide asks for each item once, so repeated entries of one item count once. A restricted entry wins."""
    kept = {}
    for r in records:
        key = scoring.item_key(r)
        if key not in kept or (r.status == "restricted" != kept[key].status):
            kept[key] = r
    return tuple(kept.values())


def outcome(notices, records, review):
    rows = [{**(t := scoring.tally(n, records[n.key], n.key in review)),
             "missed": t["restrictions"] - t["caught"] - t["to_person"],
             "missed_strict": t["restrictions"] - t["caught_strict"] - t["to_person"]} for n in notices]
    total = {k: sum(r[k] for r in rows) for k in ("restrictions", "caught", "caught_strict", "to_person", "missed", "missed_strict", "claimed")}
    share = lambda k: round(total[k] / total["restrictions"], 4) if total["restrictions"] else None  # noqa: E731
    return {**total, "false_restrictions": total.pop("claimed") - total["caught"], "notices": len(notices), "notices_to_person": len(review),
            "share_missed_strict": share("missed_strict"), "share_missed": share("missed"), "share_to_person": share("to_person"),
            "interval_missed_strict": scoring.interval(rows, "missed_strict", "restrictions")}


def score():
    changed = changed_files()
    if changed:
        raise SystemExit(f"The code changed after the freeze: {', '.join(changed)}")
    if RESULT.exists():
        raise SystemExit("reports/fresh_test.json exists. The new notices are scored once.")
    saved = json.loads(CHOSEN.read_text())
    blank = {r["no"]: Notice(r["key"], r["category"], r["text"], ()) for r in saved}
    labels, unsure = read_labels(SHEET, blank)
    notices = [Notice(n.key, n.category, n.text, merge(labels[n.key])) for n in blank.values()]
    signals, reference = json.loads((ROOT / "specs" / "confidence_rule.json").read_text())["signals"], pipeline.load_reference()
    answers = bedrock.run(notices, MODEL)
    simple, single, full, review, reasons = {}, {}, {}, set(), {}
    for n in notices:
        answer = answers[n.key]["answer"]
        first = None if answer is None else prompt.to_records(answer, n.category)
        decision = pipeline.decide(n, [first], reference, signals)
        records = pipeline.expand(n, decision.records)
        reasons[n.key] = [*decision.reasons, *pipeline.doubts(n, records)]
        simple[n.key], single[n.key], full[n.key] = merge(rules.extract(n)), merge(first or ()), merge(records)
        if reasons[n.key]:
            review.add(n.key)
    methods = {"rules": (simple, set()), "one_prompt": (single, set()), "pipeline": (full, review)}
    sure = [n for n in notices if n.key not in unsure]
    report = {
        "notices": len(notices), "unsure": sorted(unsure), "frozen": json.loads(FREEZE.read_text())["files"],
        "all_notices": {k: outcome(notices, r, v) for k, (r, v) in methods.items()},
        "without_unsure": {k: outcome(sure, r, v & {n.key for n in sure}) for k, (r, v) in methods.items()},
        "by_type": {t: {k: outcome([n for n in notices if n.category == t], r, {x for x in v if x.startswith(t)})
                        for k, (r, v) in methods.items()} for t in SHARES},
        "review_reasons": reasons, "cost_usd": round(bedrock.cost(answers.values(), MODEL), 2),
        "missed_silently_strict": [
            {"key": n.key, "label": [[r.item_id, r.status, r.restriction] for r in n.records],
             "answer": [[r.item_id, r.status, r.restriction] for r in full[n.key]]} for n in notices if n.key not in review
            and (t := scoring.tally(n, full[n.key]))["caught_strict"] < t["restrictions"]],
    }
    RESULT.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["all_notices"], indent=1))


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "airports":
        print(", ".join(airports()))
    elif command == "sheet":
        sheet(sys.argv[2:])
    else:
        {"freeze": freeze, "score": score}[command]()

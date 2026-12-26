"""Write demo/src/cases.json from stored results. It makes no model call.

python -m notam_checker.demo
"""
import json
import re
from dataclasses import asdict

from . import bedrock, briefings, explain, matching, prompt
from .dataset import ROOT, Record

OUT = ROOT / "demo" / "src" / "cases.json"
FLIGHTS = ("S26", "S01", "S03", "S40")
ERRORS = {"S40-1": "The system got this one wrong. The notice holds no readable content, so it should have gone to a person. "
                   "The model answered that it is general information, and no check caught that."}
# What a dispatcher can decide about the undecided notice. Code runs the matcher again for each choice.
CHOICES = {"S26-2": {"both": ("Closed for takeoffs and landings", "TAKEOFFS,LANDINGS"),
                     "takeoffs": ("Closed for takeoffs only", "TAKEOFFS"),
                     "landings": ("Closed for landings only", "LANDINGS")}}
STATUS = r"\bNOT AVBL\b|\bAVBL ONLY\b|\bCLSD\b|\bCLOSED\b|\bLTD\b|\bEXTD\b"
SECTION = r"\b(?:BTN|FROM)\b.+?\b(?:AND|TO)\b(?: TWY)?(?: LINK)? \w+"


def stored_answers_exist():
    return any((ROOT / "data" / "prepared" / "answers").glob("haiku-4.5_*.jsonl"))


def marks(text, records, reasons):
    """Split a notice into parts and name the field that each part supports. Plain code finds the words, not the model."""
    body = text.index("E)") + 2
    found = [("airport", m) for m in list(re.finditer(rf"\b{records[0].airport}\b", text))[:1]]
    search = lambda field, pattern: found.extend((field, m) for m in re.compile(pattern).finditer(text, body))  # noqa: E731
    if records[0].item_type == "taxiway":
        search("section", SECTION)
    if "the affected operation is uncertain" in reasons:
        search("doubt", r"\bEXC\b.*")
    if records[0].status != "information":
        if records[0].item_type == "airport":
            search("item", r"\bAD\b")
        for name in dict.fromkeys(r.item_id for r in records if r.item_type != "airport"):
            found += [("item", m) for m in list(re.compile(rf"(?<!\w){re.escape(name)}(?!\w)").finditer(text, body))[:1]]
        search("status", STATUS)
        if records[0].restriction in ("TAKEOFFS", "LANDINGS") and "doubt" not in dict(found):
            search("operation", {"TAKEOFFS": r"\bTKOF\b", "LANDINGS": r"\bLDG\b"}[records[0].restriction])
    parts, at = [], 0
    for field, m in sorted(found, key=lambda f: f[1].start()):
        if m.start() < at:
            continue
        if m.start() > at:
            parts.append({"text": text[at:m.start()], "field": None})
        parts.append({"text": m.group(), "field": field})
        at = m.end()
    return parts + ([{"text": text[at:], "field": None}] if at < len(text) else [])


def hidden(entry, plan):
    """Say why a notice is not in the briefing."""
    here = [s for s in plan.stops if any(r.airport == s.airport for r in entry.records)]
    if not here:
        return "It names an airport that this flight does not use."
    if not any(matching.active(entry, s) for s in here):
        return "It is not active within 60 minutes of the planned time."
    return f"It names a {entry.records[0].item_type} that is not on the planned route."


def shown(plan, entries):
    return [{"key": i.key, "level": i.level, "role": i.role, "sentence": explain.fixed(i, plan)} for i in matching.brief(plan, entries)]


def build():
    scenarios = {s["id"]: s for s in matching.load_scenarios() if s["id"] in FLIGHTS}
    missing = {n.key for n in briefings.notices(scenarios.values())} - {
        json.loads(line)["key"] for path in (ROOT / "data" / "prepared" / "answers").glob(f"{briefings.MODEL}_{prompt.VERSION}.jsonl")
        for line in path.read_text().splitlines()}
    if missing:
        raise SystemExit(f"No stored answer for {sorted(missing)}. This command does not call the model.")
    every = briefings.notices(scenarios.values())
    records, reasons, _ = briefings.extracted(list(scenarios.values()))
    records, reasons = briefings.with_doubts(every, records, reasons)
    flights = []
    for name in FLIGHTS:
        s, plan = scenarios[name], scenarios[name]["plan"]
        entries = briefings.entries(s, records, reasons)
        briefing = shown(plan, entries)
        notices = []
        for e in entries:
            row = {"key": e.key, "text": e.text, "start": e.start, "end": e.end, "records": [asdict(r) for r in e.records],
                   "reasons": list(e.reasons), "parts": marks(e.text, e.records, e.reasons),
                   "hidden_because": None if e.key in {i["key"] for i in briefing} else hidden(e, plan)}
            if e.key in ERRORS:
                row["known_error"] = ERRORS[e.key]
            if e.key in CHOICES:
                row["choices"] = {}
                for choice, (label, operations) in CHOICES[e.key].items():
                    new = tuple(Record(**{**asdict(r), "restriction": operations}) for r in e.records)
                    changed = [matching.Entry(x.key, x.text, x.start, x.end, new) if x is e else x for x in entries]
                    row["choices"][choice] = {"label": label, "records": [asdict(r) for r in new], "briefing": shown(plan, changed)}
            notices.append(row)
        flights.append({"id": name, "name": plan.name, "stops": [{**asdict(x), "taxiways": list(x.taxiways)} for x in plan.stops],
                        "notices": notices, "briefing": briefing})
    return {"note": "Every flight, notice and time is invented. The records are stored answers of "
                    f"{bedrock.MODELS[briefings.MODEL]['id']} from 2026-12-25.", "flights": flights}


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(build(), indent=1) + "\n")
    print(f"Wrote {OUT.relative_to(ROOT)}")

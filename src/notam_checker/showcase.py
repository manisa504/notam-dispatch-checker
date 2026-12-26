"""Write site/data.js, the numbers behind the project page, from the committed reports. It makes no model call.

python -m notam_checker.showcase
"""
import json

from . import matching
from .dataset import ROOT, Record

OUT = ROOT / "site" / "data.js"
FLIGHTS = ("S01", "S26", "S03", "S40")
STEPS = ("Extract", "Check", "WaitForDispatcher", "Save", "MarkFailed")


def load(name):
    return json.loads((ROOT / "reports" / name).read_text())


def wall():
    """Match every invented notice to each of four flights. The records are the written answers, not model output."""
    scenarios = matching.load_scenarios()
    entries = [matching.Entry(n["key"], n["text"], n["start"], n["end"], tuple(Record(**r) for r in n["records"]))
               for s in scenarios for n in s["notices"]]
    flights = []
    for s in scenarios:
        if s["id"] in FLIGHTS:
            hits = {i.key: i.level for i in matching.brief(s["plan"], entries)}
            flights.append({"name": s["plan"].name, "from": s["plan"].stops[0].airport, "to": s["plan"].stops[1].airport,
                            "hits": {n: hits[e.key] for n, e in enumerate(entries) if e.key in hits}})
    return {"notices": [e.text for e in entries], "flights": sorted(flights, key=lambda f: FLIGHTS.index(
        next(s["id"] for s in scenarios if s["plan"].name == f["name"])))}


def steps(run):
    """Return the start and the length in seconds of each step in one recorded run."""
    begun, found = {}, []
    for e in run["events"]:
        if e.get("state") in STEPS and e["event"].endswith("Entered"):
            begun[e["state"]] = e["at"]
        elif e.get("state") in STEPS and e["event"].endswith("Exited"):
            found.append({"step": e["state"], "from": begun[e["state"]], "seconds": round(e["at"] - begun[e["state"]], 2)})
    return {"seconds": run["seconds"], "steps": found}


def build():
    strict = load("gate2_extra.json")["strict"]
    outage = next(r for r in load("gate5_live/checks.json")["results"] if "tries_at_seconds" in r)
    return {"wall": wall(),
            "score": {m: {k: strict[m][k] for k in ("caught", "to_person", "missed")} for m in ("rules", "one_prompt", "pipeline")},
            "runs": {name: steps(run) for name, run in load("gate5_live/traces.json")["runs"].items()},
            "tries": outage["tries_at_seconds"]}


def text():
    return "// Made by python -m notam_checker.showcase from the files in reports and data. Do not edit it by hand.\nexport default " \
           + json.dumps(build(), separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    OUT.write_text(text())
    print(f"Wrote {OUT.relative_to(ROOT)}")

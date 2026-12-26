"""Write reports/gate3_scenarios.md, the sheet on which a person confirms the 50 written answers.

python -m notam_checker.review
"""
import json
import re

from . import demo, matching
from .dataset import ROOT, Record

OUT = ROOT / "reports" / "gate3_scenarios.md"
NAMES = {None: "Not shown", "critical": "Critical", "undecided": "Undecided", "major": "Major", "advice": "Advice"}
# Wordings that a rule can judge too simply. A person should look at these answers first.
HARD = re.compile(r"\b(?:EXC|ONLY|LTD|THRU|PPR|CAT|CATEGORY|CNL|ALTN|RESERVED|VFR|SKED|WITHOUT|NOT CLSD|FOR LDG|FOR TKOF|FOR ARR/DEP)\b|\?\?")

HEAD = """# Gate 3: The 50 flights and their written answers

Status: not confirmed. Manisha has not checked these answers yet, so every Gate 3 number stays provisional.

Claude wrote every flight, every notice and every answer. They are invented, and only the airports and runways are real. This is a research demo and not an operational aviation tool.

## How to check
1. Read the flight line, then each notice and its time.
2. Decide for yourself what a dispatcher should see, and compare that with the answer.
3. Write down the number of each notice that you disagree with, for example S11-5, and the answer that you would give.

All times are UTC. A notice counts for a stop when it is active within 60 minutes of the planned time there.

## What the answers mean
| Answer | Meaning |
|---|---|
| Critical | It stops the planned takeoff or landing at the departure or the destination. |
| Undecided | The text cannot be read, or it names a runway that the public list does not hold. A person must decide. |
| Major | It affects the alternate, or it closes a taxiway on the planned route. |
| Advice | It is worth knowing. A closed runway that the flight does not plan to use also belongs here. |
| Not shown | It does not affect this flight. |
"""


def reason(notice, plan, entry):
    """Explain a written answer in a few words, by the rule that leads to it."""
    if notice["expected"] == "undecided":
        if not notice["records"]:
            return "The text cannot be read."
        return "The public runway list does not hold this runway, so a person must check it."
    if notice["expected"] is None:
        return demo.hidden(entry, plan)
    item = matching.item(plan, entry)
    r = item.records[0]
    if r.status != "restricted":
        return f"It concerns the {item.role}, and it does not close or limit anything."
    if r.item_type == "taxiway":
        return f"Taxiway {r.item_id} is on the route at the {item.role}."
    if r.item_type == "airport":
        return f"It concerns the {item.role} airport."
    stop = next(s for s in plan.stops if s.role == item.role)
    names = [x.item_id.lstrip("0") for x in item.records]
    if stop.runway and stop.runway.lstrip("0") not in names and "ALL" not in names:
        return f"The {item.role} plans runway {stop.runway}, which is another one."
    if item.level == "advice":
        return f"The limit does not cover what the flight plans on runway {stop.runway}."
    return f"Runway {stop.runway} is the planned one at the {item.role}."


def clock(value, day):
    if value is None:
        return "no end"
    return value[11:] if value[:10] == day else f"{value[5:10]} {value[11:]}"


def text():
    flights, hard, count = [], [], {}
    for s in matching.load_scenarios():
        plan, day = s["plan"], s["stops"][0]["time"][:10]
        lines = [f"### {s['id']}: {plan.name}, {day}", "", "| Stop | Airport | Time | Runway | Taxiways |", "|---|---|---|---|---|"]
        lines += [f"| {x.role.capitalize()} | {x.airport} | {clock(x.time, day)} | {x.runway or 'any'} | {', '.join(x.taxiways) or 'none given'} |" for x in plan.stops]
        lines += ["", "| Notice | Text | Active | Answer | Why |", "|---|---|---|---|---|"]
        for n in s["notices"]:
            entry = matching.Entry(n["key"], n["text"], n["start"], n["end"], tuple(Record(**r) for r in n["records"]))
            count[n["expected"]] = count.get(n["expected"], 0) + 1
            row = (n["key"], f"`{n['text'].replace('|', '/')}`", f"{clock(n['start'], day)} to {clock(n['end'], day)}", f"**{NAMES[n['expected']]}**", reason(n, plan, entry))
            lines.append("| " + " | ".join(row) + " |")
            if n["expected"] == "undecided" or HARD.search(n["text"].split("E)", 1)[1]):
                hard.append(f"| {row[0]} | {row[1]} | {row[3]} | {row[4]} |")
        flights.append("\n".join(lines))
    total = sum(count.values())
    summary = ", ".join(f"{count.get(k, 0)} {NAMES[k].lower()}" for k in NAMES)
    return "\n".join([HEAD, f"The {len(flights)} flights hold {total} notices: {summary}.", "",
                      "## Check these first", f"These {len(hard)} notices are undecided or contain an exception or a condition. A fixed rule can judge them too simply.", "",
                      "| Notice | Text | Answer | Why |", "|---|---|---|---|", *hard, "", "## All flights", "", "\n\n".join(flights), ""])


if __name__ == "__main__":
    OUT.write_text(text())
    print(f"Wrote {OUT.relative_to(ROOT)}")

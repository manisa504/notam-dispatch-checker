"""Match notices to one flight with plain code, as defined in specs/matching.md."""
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from . import dataset, rules

WINDOW = timedelta(minutes=60)
LEVELS = ("critical", "undecided", "major", "advice")
ROLES = ("departure", "destination", "alternate")
OPERATION = {"departure": "TAKEOFFS", "destination": "LANDINGS", "alternate": "LANDINGS"}
SPOKEN = {w: w[0] for w in ("ALPHA ALFA BRAVO CHARLIE DELTA ECHO FOXTROT GOLF HOTEL INDIA JULIETT JULIET KILO LIMA MIKE "
                            "NOVEMBER OSCAR PAPA QUEBEC ROMEO SIERRA TANGO UNIFORM VICTOR WHISKEY XRAY YANKEE ZULU").split()}


@dataclass(frozen=True)
class Stop:
    role: str
    airport: str
    time: str
    runway: str | None = None
    taxiways: tuple = ()


@dataclass(frozen=True)
class Flight:
    name: str
    stops: tuple


@dataclass(frozen=True)
class Entry:
    """One notice after extraction. Any reason means that a person must decide it."""
    key: str
    text: str
    start: str
    end: str | None
    records: tuple
    reasons: tuple = ()


@dataclass(frozen=True)
class Item:
    key: str
    level: str
    role: str
    airport: str
    records: tuple
    text: str
    start: str
    end: str | None
    reasons: tuple


def active(entry, stop):
    planned = datetime.fromisoformat(stop.time)
    begins = datetime.fromisoformat(entry.start)
    return begins <= planned + WINDOW and (entry.end is None or datetime.fromisoformat(entry.end) >= planned - WINDOW)


def taxiway_name(name):
    words = re.sub(r"\b(?:TWY|TXL|TAXIWAY|TAXILANE)\b", " ", name.upper()).split()
    return "".join(SPOKEN.get(w, w) for w in words)


def level(record, stop):
    """Return how serious one record is for one stop, or None when it does not affect the stop."""
    if record.airport != stop.airport:
        return None
    if record.item_type == "taxiway":
        route = {taxiway_name(t) for t in stop.taxiways}
        if not route & {taxiway_name(part) for part in record.item_id.upper().split(" WITH ")}:
            return None
        return "major" if record.status == "restricted" else "advice"
    applies = OPERATION[stop.role] in (record.restriction or "TAKEOFFS,LANDINGS")
    if record.item_type == "runway":
        name = record.item_id.strip().upper().lstrip("0")
        planned = not stop.runway or name in ("ALL", stop.runway.lstrip("0"))
        if not (planned and applies):
            # A restricted runway is always shown, because it reduces the choices of the crew.
            return "advice" if record.status == "restricted" else None
    if not applies:
        return None
    if record.status != "restricted":
        return "advice"
    return "major" if stop.role == "alternate" else "critical"


def item(flight, entry):
    """Return the briefing item for one notice, or None when the notice does not affect the flight."""
    stops = [s for s in flight.stops if active(entry, s)]
    if entry.reasons:
        places = {rules.airport_of(entry.text)} - {""} | {r.airport for r in entry.records}
        hits = [("undecided", s, ()) for s in stops if not places or s.airport in places]
    else:
        hits = [(found, s, r) for s in stops for r in entry.records if (found := level(r, s))]
    if not hits:
        return None
    best, stop, _ = min(hits, key=lambda h: (LEVELS.index(h[0]), ROLES.index(h[1].role)))
    records = entry.records if entry.reasons else tuple(r for found, s, r in hits if found == best and s == stop)
    return Item(entry.key, best, stop.role, stop.airport, records, entry.text, entry.start, entry.end, entry.reasons)


def brief(flight, entries):
    items = [i for i in (item(flight, e) for e in entries) if i]
    return sorted(items, key=lambda i: (LEVELS.index(i.level), ROLES.index(i.role), i.start, i.key))


def load_scenarios():
    data = json.loads((dataset.ROOT / "data" / "scenarios.json").read_text())["scenarios"]
    for s in data:
        s["plan"] = Flight(s["flight"], tuple(Stop(**{**x, "taxiways": tuple(x["taxiways"])}) for x in s["stops"]))
    return data

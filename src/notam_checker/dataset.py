"""Load the Knots notices and turn their labels into typed records."""
import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
KNOTS = RAW / "knots" / "data" / "output"
TYPES = ("runway", "taxiway", "airport")
CHINESE = re.compile(r"[\u3400-\u9fff]")
STATUS = {
    "ltd": "restricted",
    "open": "open",
    "tips": "information",
    "taxiway_closure": "restricted",
    "taxiway_restriction": "restricted",
    "intersection_closure": "restricted",
    "intersection_restriction": "restricted",
    "rapid_exit_taxiway_closure": "restricted",
}


@dataclass(frozen=True)
class Record:
    airport: str
    item_type: str
    item_id: str | None
    status: str
    restriction: str | None
    label: str


@dataclass(frozen=True)
class Notice:
    key: str
    category: str
    text: str
    records: tuple[Record, ...]


def clean(text):
    """Remove the message ending and join lines."""
    text = re.sub(r"\)?\s*NNNN\s*$", "", text.strip())
    return re.sub(r"\s+", " ", text).strip()


def label_rows(raw):
    """The dataset stores one item as flat fields and several items as a list."""
    fields = raw["manual_fields"]
    return fields["rows"] if "rows" in fields else [fields]


def records(raw):
    kind, result = raw["category"], []
    for row in label_rows(raw):
        label = row["restriction_Type" if kind == "airport" else "status_type"]
        if kind == "taxiway":
            item = row["taxiway"] or row["intersection_with"]
            detail = "; ".join(filter(None, [label, row["section"], row["intersection_with"]]))
        else:
            item = row["airport"] if kind == "airport" else row["runway"]
            detail = row.get("affect_region")
        item = None if item is None else str(item).strip()
        result.append(Record(row["airport"], kind, item, STATUS[label], detail, label))
    return tuple(result)


def load_raw(name):
    return json.loads((KNOTS / f"{name}.json").read_text(encoding="utf-8"))["records"]


def load():
    """Return the notices of the three starting types that contain no Chinese text."""
    return [
        Notice(f"{name}:{raw['id']}", name, clean(raw["raw_text"]), records(raw))
        for name in TYPES
        for raw in load_raw(name)
        if not CHINESE.search(raw["raw_text"])
    ]


def _bare(runway):
    return runway.strip().upper().lstrip("0")


def load_airports():
    with open(RAW / "airports.csv", encoding="utf-8") as handle:
        return {row[c] for row in csv.DictReader(handle) for c in ("ident", "icao_code", "gps_code") if row[c]}


def load_runways():
    known = defaultdict(set)
    with open(RAW / "runways.csv", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            known[row["airport_ident"]] |= {_bare(row["le_ident"]), _bare(row["he_ident"])} - {""}
    return dict(known)


def runway_known(airport, runway, known):
    """Compare without leading zeros. ALL is valid at any airport that has a listed runway."""
    ends = {_bare(end) for end in known.get(airport, ())}
    return bool(ends) and (runway.strip().upper() == "ALL" or _bare(runway) in ends)

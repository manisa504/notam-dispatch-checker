"""The validated pipeline: check identifiers, judge confidence and send unclear notices to a person."""
import re
from collections import Counter
from dataclasses import dataclass, replace

from . import dataset, rules, scoring

SIGNALS = ("repeats", "detail", "rules")
REVIEW_LIMIT = 0.25
# Wording for these patterns came from development and validation notices and from the rules requested after the Gate 2 review.
NO_ALTERNATE = re.compile(
    r"\b(?:CANNOT|NOT|PROHIBITED|UNAVAILABLE)\b[^.]{0,60}\b(?:ALTN|ALTERNATE|DIVERSIONS?|DIVERTS?)\b(?! (?:APCH|PROC|RWY|TWY|ROUTE))"
    r"|\bNO (?:DIVERTS?|DIVERSIONS?|ALTN|ALTERNATES?)\b"
    r"|\b(?:ALTN|ALTERNATE|DIVERSIONS?)\b[^.]{0,30}\b(?:NOT (?:AVBL|ACCEPTED|PERMITTED|ALLOWED)|PROHIBITED)\b")
AIRCRAFT_LIMIT = re.compile(
    r"\bWING ?-?SPAN\b|\bRFFS?\b|\bFIRE ?-?FIGHTING\b|\bCODE (?:LETTER )?[A-F]\b|\bBOEING\b|\bAIRBUS\b|\bB7\d\d|\bA3\d\d"
    r"|\bACFT TYPES?\b|\bTYPES? OF (?:ACFT|AIRCRAFT)\b|\bMTO[WM]\b|\bHELICOPTERS?\b|\bJET (?:ACFT|AIRCRAFT)\b|\bPROPELLER\b")
RANGE = re.compile(r"\b([A-Z]{1,3})(\d{1,3}) THRU ([A-Z]{1,3})(\d{1,3})\b")
LONGEST_RANGE = 30
TAXIWAY_NAME = re.compile(r"[A-Z0-9][A-Z0-9 /\-]{0,19}")


@dataclass(frozen=True)
class Reference:
    airports: set
    runways: dict


@dataclass(frozen=True)
class Decision:
    """Review means that the workflow stops here until a person decides. The proposed records stay visible."""
    key: str
    text: str
    records: tuple
    reasons: tuple

    @property
    def review(self):
        return bool(self.reasons)


def load_reference():
    return Reference(dataset.load_airports(), dataset.load_runways())


def _in_text(name, text):
    return re.search(rf"(?<![A-Z0-9]){re.escape(name)}(?![A-Z0-9])", text) is not None


def _runway_in_text(name, text):
    return re.search(rf"(?<!\d)0?{re.escape(name.lstrip('0'))}(?![0-9LRC])", text) is not None


def check(notice, records, reference):
    """Return every identifier problem. Plain code decides validity, not the model."""
    text, problems = notice.text.upper(), []
    location = rules.airport_of(text)
    for airport in dict.fromkeys(r.airport for r in records):
        if airport != location:
            problems.append(f"airport {airport} is not the location of the notice")
        if airport not in reference.airports:
            problems.append(f"airport {airport} is not listed")
    for r in records:
        name = (r.item_id or "").upper()
        if r.item_type == "runway":
            if name != "ALL" and not _runway_in_text(name, text):
                problems.append(f"runway {name} is not in the text")
            if not dataset.runway_known(r.airport, name, reference.runways):
                problems.append(f"runway {name} is not listed for {r.airport}")
        elif r.item_type == "taxiway":
            for part in name.split(" WITH "):
                if not TAXIWAY_NAME.fullmatch(part):
                    problems.append(f"taxiway name {part} has an unexpected format")
                elif not _in_text(part, text):
                    problems.append(f"taxiway {part} is not in the text")
    return list(dict.fromkeys(problems))


def _shape(records, detail=False):
    return Counter((scoring.item_key(r), r.status, scoring.restriction_value(r) if detail else None) for r in records)


def decide(notice, runs, reference, signals):
    """The first run is the answer. The other runs only measure how stable it is."""
    answer = runs[0]
    if answer is None:
        return Decision(notice.key, notice.text, (), ("the model gave no usable answer",))
    if not answer:
        return Decision(notice.key, notice.text, (), ("no item was found",))
    reasons = check(notice, answer, reference)
    if "repeats" in signals and any(r is None or _shape(r) != _shape(answer) for r in runs[1:]):
        reasons.append("repeated answers disagree")
    if "detail" in signals and any(r is None or _shape(r, True) != _shape(answer, True) for r in runs[1:]):
        reasons.append("repeated answers disagree in detail")
    if "rules" in signals and _shape(rules.extract(notice)) != _shape(answer):
        reasons.append("keyword rules disagree")
    return Decision(notice.key, notice.text, answer, tuple(reasons))


def ranges(text):
    """Return the names in each THRU range, and whether every THRU in the text could be written out."""
    text, found = text.upper(), []
    for a, low, b, high in RANGE.findall(text):
        if a == b and 0 < int(high) - int(low) <= LONGEST_RANGE:
            found.append([f"{a}{i}" for i in range(int(low), int(high) + 1)])
    return found, len(found) == len(re.findall(r"\bTHRU\b", text))


def expand(notice, records):
    """Add the middle of a range such as E5 THRU E10 when the answer holds at least one name of that range."""
    if notice.category != "taxiway":
        return records
    result = list(records)
    for group in ranges(notice.text)[0]:
        by_name = {r.item_id.upper(): r for r in result}
        known = [by_name[name] for name in group if name in by_name]
        if known:
            result += [replace(known[0], item_id=name, restriction=known[0].label) for name in group if name not in by_name]
    return tuple(result)


def doubts(notice, records):
    """Checks added after Gate 2. They are separate from decide, so the frozen Gate 2 result can still be reproduced."""
    reasons, simple = [], {scoring.item_key(r): r for r in rules.extract(notice)}
    for r in records:
        if r.item_type == "taxiway" or r.status != "restricted" or len(scoring.restriction_value(r)) == 2:
            continue
        other = simple.get(scoring.item_key(r))
        if other is None or scoring.restriction_value(other) != scoring.restriction_value(r):
            reasons.append("the affected operation is uncertain")
    text = notice.text.upper()
    if re.search(r"\b(?:CLSD|CLOSED)\b", text) and not any(r.status == "restricted" for r in records):
        reasons.append("the text says closed but no restriction was found")
    groups, complete = ranges(text)
    names = {(r.item_id or "").upper() for r in records}
    if not complete or (notice.category == "taxiway" and any(not set(g) <= names for g in groups)):
        reasons.append("a THRU range is not complete in the answer")
    if NO_ALTERNATE.search(text):
        reasons.append("the airport may not be used as an alternate")
    if AIRCRAFT_LIMIT.search(text) and any(r.status == "information" for r in records):
        reasons.append("an aircraft limit was read as information")
    return list(dict.fromkeys(reasons))


def choose(options):
    """Fewest silent misses among the options that respect the review limit. A smaller review share breaks a tie."""
    allowed = [o for o in options if o["share"] <= REVIEW_LIMIT]
    return min(allowed or options, key=lambda o: (o["missed"], o["share"], len(o["signals"])))

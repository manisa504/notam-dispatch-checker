"""Keyword and pattern rules. This is the simple baseline, written from development notices only."""
import re

from .dataset import Record

BOTH = "TAKEOFFS,LANDINGS"
END = r"\d{1,2}[LRC]?"
RUNWAY = re.compile(rf"\b(?:RWY|RUNWAY)S?[\s-]*({END}(?:\s*/\s*{END})?(?:\s*(?:,|AND|&)\s*{END}\s*/\s*{END})*)(?![\dA-Z])")
CLOSED = re.compile(r"\bCLSD\b|\bCLOSED\b|\bCLOSURE\b|\bUNAVAILABLE\b|\b(?:AVBL|AVAILABLE)\b.*\bONLY\b|\bNOT AVBL\b|\bNOT AVAILABLE\b|\bSUSPENDED\b|\bRESERVED\b|"
                    r"\bPROHIBITED\b|\bNOT USABLE\b|\bU/S\b|\bRESTRICTED\b|\bNOT ALLOWED\b|\bAVBL ONLY\b|\bONLY AVBL\b")
OPEN = re.compile(r"\bNOT CLSD\b|\bNOT CLOSED\b|\bOPEN(?:ED)?\b|\bOPN\b|^(?:AD|RWY [\d/LRC]+) AVBL\b(?!.*\bONLY\b)|\bCLOSURE\b.*\b(?:CNL|SUSPENDED|CANCELLED)\b|\bAVBL FOR OPS\b")
HOURS = re.compile(r"\bHRS?\b|\bHOURS?\b|\bSKED\b|\bEXTENDED\b|\bEXTD\b|\bOPN\b|\bOPEN(?:ED)?\b")
SUPPLY = re.compile(r"\bAVGAS\b|\bFUEL\b|\bJET ?A|\b100LL\b|\bRFFS\b|\bFIRE FIGHTING\b")
AIRPORT_CLOSED = re.compile(r"\b(?:AD|AERODROME|AIRPORT)\b[^.:]{0,40}\b(?:CLSD|CLOSED|NOT AVBL|RESERVED)\b|\bAD USE RESTRICTIONS\b")
NAME = r"(?:(?!TWY|TXL|INT|BTN|AND|RWY|TO\b|OF\b|IS\b)[A-Z]{1,2}\d{0,3}[A-Z]?|\d{1,3}[A-Z]?|ALPHA|BRAVO|CHARLIE|DELTA|ECHO|LIMA|KILO)"
TAXI = r"(?:TWYS?|TXLS?|TAXIWAYS?|TAXILANES?)"


def body(text):
    return text.split("E)", 1)[-1].upper().strip()


def airport_of(text):
    match = re.match(r"A\)\s*(\w{4})", text)
    return match[1] if match else ""


def operations(text):
    if re.search(r"\bEXC(?:EPT)? (?:FOR )?(?:TKOF|TAKE ?OFF|DEP)", text):
        return "LANDINGS"
    if re.search(r"\bEXC(?:EPT)? (?:FOR )?(?:LDG|LANDING|ARR)", text):
        return "TAKEOFFS"
    landing = re.search(r"\bLDG\b|\bLANDINGS?\b", text)
    takeoff = re.search(r"\bTKOF\b|\bTAKE ?-?OFFS?\b|\bDEPARTURES?\b", text)
    if bool(landing) == bool(takeoff):
        return BOTH
    return "LANDINGS" if landing else "TAKEOFFS"


def status_of(text):
    if OPEN.search(text):
        return "open", "open"
    return ("restricted", "ltd") if CLOSED.search(text) else ("information", "tips")


def runway(notice):
    airport, text, result = airport_of(notice.text), body(notice.text), {}
    for sentence in re.split(r"\.\s+|\.$", text):
        ends = [e for m in RUNWAY.finditer(sentence) for e in re.findall(END, m[1])]
        status, label = status_of(sentence)
        for end in ends:
            if end not in result or (result[end].status == "information" and status != "information"):
                result[end] = Record(airport, "runway", end, status, operations(sentence), label)
    if not result:
        status, label = status_of(text)
        result["ALL"] = Record(airport, "runway", "ALL", status, operations(text), label)
    return tuple(result.values())


def airport(notice):
    code, text = airport_of(notice.text), body(notice.text)
    hours = HOURS.search(text)
    closed = AIRPORT_CLOSED.search(text)
    if closed and (not hours or closed.start() < hours.start()):
        status, label = "restricted", "ltd"
    elif SUPPLY.search(text) and not hours:
        status, label = "information", "tips"
    elif hours:
        status, label = "open", "open"
    else:
        status, label = status_of(text)
    return (Record(code, "airport", code, status, operations(text) if status == "restricted" else BOTH, label),)


def taxiway(notice):
    code, text = airport_of(notice.text), body(notice.text)
    limited = not re.search(r"\bCLSD\b|\bCLOSED\b|\bNOT AVBL\b|\bNOT AVAILABLE\b", text)
    rapid = bool(re.search(r"\bRAPID EXIT\b|\bRET\b", text))
    ending = "restriction" if limited else "closure"
    text = re.split(r"\bRMK\b|\bREF\b", text)[0]
    text = re.sub(r"\b(?:DUE(?: TO)?|CAUSE) (?:WIP|MAINT|CONST|EXER|MAINTENANCE)\b[: ]*|\b(?:ACFT|PRKG) (?=STAND)", "", text)
    text = re.sub(r"^DUE TO [A-Z ]*?(?=\b(?:TWY|TXL|TAXI))", "", text)
    place = rf"(?:{TAXI}\s+)?[^,()]+?"
    stop = rf"(?=,|\)|\.|-?\s*CLSD|\s*CLOSED|\s+NOT\b|\s+{TAXI}\s|$)"
    item = re.compile(
        rf"(?:(?P<word>{TAXI})\s+|(?<=,)\s*|\bAND\s+)['\"]?(?P<name>{NAME})['\"]?(?=[\s,.()\-:]|$)"
        rf"(?:\s*\(INT OF (?P<int>{NAME})\)|\s*\(?(?:BTN|BTW|BETWEEN|FM|FROM)\s+(?P<a>{place})\s+(?:AND|TO)\s+(?P<b>{TAXI}?\s*[^,().]+?){stop}\)?"
        rf"|\s+(?P<side>(?:NORTH|SOUTH|EAST|WEST) OF (?:{TAXI}|RWY)?\s*[\w/]+))?")
    result = []
    for m in item.finditer(text):
        if m["int"]:
            name, label, detail = f"{m['name']} WITH {m['int']}", f"intersection_{ending}", f"{m['name']} WITH {m['int']}"
        else:
            name, label = m["name"], "rapid_exit_taxiway_closure" if rapid and not limited else f"taxiway_{ending}"
            detail = f"{m['a'].strip()} - {m['b'].strip()}" if m["a"] else m["side"]
            detail = re.sub(r"\bSPOT\b", "STAND", detail) if detail else None
        result.append(Record(code, "taxiway", name, "restricted", "; ".join(filter(None, [label, detail])), label))
    return tuple(result)


def extract(notice):
    return {"runway": runway, "airport": airport, "taxiway": taxiway}[notice.category](notice)

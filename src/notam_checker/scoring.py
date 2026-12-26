"""Compare extracted records with the labels, as defined in specs/evaluation.md."""
import random
import re

FIELDS = ("status", "restriction")


def item_key(record):
    item = re.sub(r"\b(?:TWY|TXL|TAXIWAY|TAXILANE|RWY)\b|['\"]", " ", (record.item_id or "").upper())
    item = " ".join(item.split())
    if record.item_type == "runway":
        item = item.lstrip("0")
    if " WITH " in item:
        item = " WITH ".join(sorted(item.split(" WITH ")))
    return record.airport.upper(), item


def restriction_value(record):
    """An empty operation means takeoffs and landings, which is the dataset default."""
    text = (record.restriction or "").upper()
    if record.item_type != "taxiway":
        return frozenset(text.replace(" ", "").split(",")) if text else frozenset({"TAKEOFFS", "LANDINGS"})
    text = re.sub(r"\bAPRON\b", "APN", re.sub(r"\b(?:SPOT|STANDS)\b", "STAND", text))
    return " ".join(re.sub(r"\b(?:TWYS?|TXLS?|TAXIWAYS?|TAXILANES?|BTN|AND|TO|OF|ACFT|PRKG)\b|[^A-Z0-9_/]", " ", text).split())


def pair(gold, predicted):
    """Match items one to one by airport and identifier. Prefer the pair that agrees on more fields."""
    options = sorted(
        ((-(g.status == p.status) * 2 - (restriction_value(g) == restriction_value(p)), i, j)
         for i, g in enumerate(gold) for j, p in enumerate(predicted) if item_key(g) == item_key(p)))
    left, right = {}, set()
    for _, i, j in options:
        if i not in left and j not in right:
            left[i] = j
            right.add(j)
    return left


def tally(notice, predicted, review=False):
    gold = notice.records
    matched = pair(gold, predicted)
    both = [(g, predicted[matched[i]]) for i, g in enumerate(gold) if i in matched]
    restricted = [i for i, g in enumerate(gold) if g.status == "restricted"]
    # A notice sent to a person is read in full, so none of its items count as caught or missed.
    caught = [] if review else [i for i in restricted if i in matched and predicted[matched[i]].status == "restricted"]
    # The strict score also needs the same operations. A taxiway label names no operation, so only its status counts.
    strict = [i for i in caught if gold[i].item_type == "taxiway"
              or restriction_value(gold[i]) == restriction_value(predicted[matched[i]])]
    exact = sum(g.status == p.status and restriction_value(g) == restriction_value(p) for g, p in both)
    claimed = 0 if review else sum(p.status == "restricted" for p in predicted)
    return {
        "notices": 1, "items": len(gold), "returned": len(predicted), "found": len(both), "exact": exact,
        "perfect": int(exact == len(gold) == len(predicted)),
        "status_ok": sum(g.status == p.status for g, p in both),
        "restriction_ok": sum(restriction_value(g) == restriction_value(p) for g, p in both),
        "restrictions": len(restricted), "caught": len(caught), "caught_strict": len(strict), "claimed": claimed,
        "to_person": len(restricted) if review else 0, "reviewed": int(review),
        "missed_items": [] if review else [gold[i].item_id for i in restricted if i not in caught],
    }


def _share(a, b):
    return round(a / b, 4) if b else None


def interval(rows, top, bottom, rounds=1000):
    """95 percent bootstrap interval. It draws whole notices, because items in one notice are related."""
    rows = [r for r in rows if r[bottom]]
    if not rows:
        return None
    rng, values = random.Random(7), []
    for _ in range(rounds):
        draw = rng.choices(rows, k=len(rows))
        values.append(sum(r[top] for r in draw) / sum(r[bottom] for r in draw))
    values.sort()
    return [round(values[int(rounds * 0.025)], 4), round(values[int(rounds * 0.975) - 1], 4)]


def summarize(rows):
    total = {k: sum(r[k] for r in rows) for k in rows[0] if k != "missed_items"}
    return {
        "notices": total["notices"],
        "items": total["items"],
        "identifier_recall": _share(total["found"], total["items"]),
        "identifier_precision": _share(total["found"], total["returned"]),
        "status_accuracy_on_found_items": _share(total["status_ok"], total["found"]),
        "restriction_accuracy_on_found_items": _share(total["restriction_ok"], total["found"]),
        "exact_match": _share(total["exact"], total["items"]),
        "notices_fully_correct": _share(total["perfect"], total["notices"]),
        "restrictions": total["restrictions"],
        "restrictions_caught": total["caught"],
        "restrictions_missed": total["restrictions"] - total["caught"] - total["to_person"],
        "restrictions_to_person": total["to_person"],
        "notices_to_person": total["reviewed"],
        "share_of_notices_to_person": _share(total["reviewed"], total["notices"]),
        "restriction_recall": _share(total["caught"], total["restrictions"]),
        "restriction_recall_interval": interval(rows, "caught", "restrictions"),
        "false_restrictions": total["claimed"] - total["caught"],
    }


def score(notices, predictions, review=frozenset()):
    rows = {n.key: tally(n, tuple(predictions.get(n.key, ())), n.key in review) for n in notices}
    result = {"all": summarize(list(rows.values()))}
    for kind in sorted({n.category for n in notices}):
        result[kind] = summarize([rows[n.key] for n in notices if n.category == kind])
    return result

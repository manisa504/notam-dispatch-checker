"""Group near duplicates and assign whole groups to one split."""
import random
import re
from collections import Counter, defaultdict

THRESHOLD = 0.8
SEED = 20251225
SIZES = {"test": 1000, "validation": 349, "development": 520}


def shingles(text, size=4):
    return {text[i:i + size] for i in range(max(1, len(text) - size + 1))}


def mask(text):
    """Hide the location line and every digit so that repeated templates match."""
    return re.sub(r"\d+", "0", re.sub(r"^A\)\s*\S+\s*", "", text))


def _similar(a, b, threshold):
    if min(len(a), len(b)) < threshold * max(len(a), len(b)):
        return False
    shared = len(a & b)
    return shared >= threshold * (len(a) + len(b) - shared)


def links(notices, threshold):
    """Return index pairs whose full or masked texts reach the Jaccard threshold."""
    full = [shingles(n.text.upper()) for n in notices]
    masked = [shingles(mask(n.text.upper())) for n in notices]
    return {
        (i, j)
        for j in range(len(notices))
        for i in range(j)
        if _similar(full[i], full[j], threshold) or _similar(masked[i], masked[j], threshold)
    }


def groups(count, pairs):
    parent = list(range(count))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in sorted(pairs):
        parent[find(j)] = find(i)
    found = defaultdict(list)
    for i in range(count):
        found[find(i)].append(i)
    return list(found.values())


def make(notices, pairs=None):
    """Place the largest groups first, each in the split that most needs its notice types."""
    if sum(SIZES.values()) != len(notices):
        raise ValueError(f"The split sizes add up to {sum(SIZES.values())}, but there are {len(notices)} notices.")
    found = groups(len(notices), links(notices, THRESHOLD) if pairs is None else pairs)
    random.Random(SEED).shuffle(found)
    found.sort(key=len, reverse=True)
    totals = Counter(n.category for n in notices)
    room = dict(SIZES)
    quota = {s: {c: size * totals[c] / len(notices) for c in totals} for s, size in SIZES.items()}
    result = {s: [] for s in SIZES}
    for group in found:
        kinds = Counter(notices[i].category for i in group)
        fits = [s for s in SIZES if room[s] >= len(group)]
        if not fits:
            raise ValueError("A group of near duplicates is too large for the remaining space.")
        best = max(fits, key=lambda s: sum(k * quota[s][c] for c, k in kinds.items()) / SIZES[s])
        room[best] -= len(group)
        for category, k in kinds.items():
            quota[best][category] -= k
        result[best] += [notices[i].key for i in group]
    return {s: sorted(keys) for s, keys in result.items()}

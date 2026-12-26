"""Build the Lambda package. LocalStack and AWS use the same files, only the reference list differs."""
import csv
import io
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The labeling code needs a library that Lambda does not have, and no Lambda uses it.
LEFT_OUT = {"labeling.py"}
INVENTED = {"airports": [{"ident": "KDEM", "icao_code": "KDEM", "gps_code": "KDEM"}],
            "runways": [{"airport_ident": "KDEM", "le_ident": "13", "he_ident": "31"}]}


def reference():
    """The real OurAirports lists, reduced to the columns that the checks read."""
    result = {}
    for name, rows in INVENTED.items():
        with open(ROOT / "data" / "raw" / f"{name}.csv", encoding="utf-8") as handle:
            result[name] = [{c: r[c] for c in rows[0]} for r in csv.DictReader(handle)]
    return result


def files(lists):
    found = {str(p.relative_to(ROOT)): p.read_bytes() for p in sorted((ROOT / "src" / "notam_checker").glob("*.py")) if p.name not in LEFT_OUT}
    found["specs/confidence_rule.json"] = (ROOT / "specs" / "confidence_rule.json").read_bytes()
    for name, rows in lists.items():
        out = io.StringIO()
        writer = csv.DictWriter(out, rows[0])
        writer.writeheader()
        writer.writerows(rows)
        found[f"data/raw/{name}.csv"] = out.getvalue().encode()
    return found


def build(target, lists):
    target = Path(target)
    shutil.rmtree(target, ignore_errors=True)
    for name, content in files(lists).items():
        path = target / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(0o644)
    return target


if __name__ == "__main__":
    print(build(sys.argv[1], reference()))

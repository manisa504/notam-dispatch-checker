"""README.md stands alone: it shows every diagram and screenshot, and its numbers equal the reports."""
import json
import re

import pytest

from notam_checker.dataset import ROOT

README = (ROOT / "README.md").read_text()
load = lambda name: json.loads((ROOT / "reports" / name).read_text())  # noqa: E731
row = lambda start: next(line for line in README.splitlines() if line.startswith(start))  # noqa: E731


def test_every_local_file_in_the_readme_exists():
    links = re.findall(r'\]\((?!http|#)([^)]+)\)|(?:src|srcset)="(?!http)([^"]+)"', README)
    assert len(links) > 40
    for a, b in links:
        assert (ROOT / (a or b)).exists(), a or b


def test_every_section_link_has_a_heading():
    slugs = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-") for h in re.findall(r"^#+ (.+)$", README, re.M)}
    assert set(re.findall(r"\]\(#([^)]+)\)", README)) <= slugs


def test_the_readme_shows_every_diagram_and_every_picture():
    shown = set(re.findall(r"!\[[^\]]+\]\(site/diagrams/(\w+)\.webp\)", README))
    assert shown == {p.stem for p in (ROOT / "site" / "diagrams").glob("*.webp")} and len(shown) == 8
    for picture in (ROOT / "docs" / "readme").iterdir():
        assert f"docs/readme/{picture.name}" in README, picture.name
    assert all('alt="' in tag for tag in re.findall(r"<img[^>]+>", README))


def test_moving_pictures_have_a_still_version_and_stay_small():
    for name in re.findall(r'srcset="docs/readme/(\w+)-still\.webp"', README):
        assert f'src="docs/readme/{name}.webp"' in README
        assert (ROOT / "docs" / "readme" / f"{name}.webp").stat().st_size < 3_000_000


@pytest.mark.parametrize("start, method", [("| Full pipeline | 3", "pipeline"), ("| One prompt, Claude", "one_prompt"), ("| Keyword rules | 17", "rules")])
def test_the_result_table_equals_the_strict_score(start, method):
    text = re.search(r"\{.*\}", (ROOT / "site" / "data.js").read_text(), re.S).group()  # The page tests compare this file with the reports.
    score, line = json.loads(text)["score"][method], row(start)
    for key in ("missed", "caught"):
        assert f"{score[key] / 1183 * 100:.1f}% ({score[key]:,})" in line
    assert f"{score['to_person'] / 1183 * 100:.1f}%" in line


def test_the_flight_table_equals_the_first_run_and_is_provisional():
    gate3 = load("gate3.json")
    methods = [gate3[m] for m in ("keyword_rules", "one_prompt", "full_pipeline")]
    for start, key in (("| Shown at the correct", "shown_at_the_correct_level"), ("| Sent to a person | 0", "sent_to_a_person"), ("| Shown at a wrong", "wrong_level"), ("| Missed silently (none", "missed_silently")):
        assert re.findall(r"\| (\d+)(?= \|)", row(start)) == [str(m[key]) for m in methods]
    if not gate3["answers_confirmed_by_manisha"]:
        assert "These numbers are provisional" in README
    assert "with the added checks" not in README.lower()


def test_the_live_run_equals_the_saved_checks():
    live = load("gate5_live/checks.json")
    table = README.split("### On AWS")[1].split("### On 50")[0]
    assert len(re.findall(r"^\| ", table, re.M)) - 1 == live["checks"] == live["passed"]
    outage = next(c for c in live["results"] if "tries_at_seconds" in c)["tries_at_seconds"]
    assert "{}, {}, {} and {} seconds".format(*outage) in README
    assert f"{live['bedrock_cost_usd']} dollars" in README


def test_the_readme_starts_with_the_problem_and_says_what_it_is_not():
    heads = re.findall(r"^## (.+)$", README, re.M)
    assert heads[:2] == ["The problem", "What if this project did not exist?"]
    assert "not an operational aviation tool" in README.split("## The problem")[0]

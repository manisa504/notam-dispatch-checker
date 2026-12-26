"""Gates 7 and 8: the project page and the film show the measured numbers and nothing private."""
import json
import re
import xml.etree.ElementTree as ET

import pytest

from notam_checker import showcase
from notam_checker.dataset import ROOT

PAGE = (ROOT / "site" / "index.html").read_text()
WORDS = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", PAGE))
EXTRA = json.loads((ROOT / "reports" / "gate2_extra.json").read_text())["strict"]
FACTS = json.loads((ROOT / "reports" / "facts.json").read_text())
percent = lambda share: f"{share * 100:.1f}%"  # noqa: E731


@pytest.mark.parametrize("name", FACTS)
def test_every_fact_of_the_film_equals_its_source(name):
    fact = FACTS[name]
    value = json.loads((ROOT / fact["source"]).read_text())
    for part in fact["field"].split("."):
        value = value[part]
    assert fact["value"] == round(value * 100, 1)


def test_the_film_text_holds_no_measured_number_of_its_own():
    text = " ".join(s["text"] for s in json.loads((ROOT / "video" / "script.json").read_text()))
    assert set(re.findall(r"{{(\w+)}}", text)) == {"missed_silently", "sent_to_person", "one_prompt_missed"}
    assert not re.search(r"\d", re.sub(r"{{\w+}}", "", text))


def test_the_captions_show_the_facts():
    captions = (ROOT / "site" / "media" / "captions.vtt").read_text()
    for name in ("missed_silently", "sent_to_person", "one_prompt_missed"):
        assert f"{FACTS[name]['value']} percent" in captions


def test_the_page_data_is_up_to_date():
    assert (ROOT / "site" / "data.js").read_text() == showcase.text()


def test_the_table_equals_the_reports():
    rows = {re.sub(r"<[^>]+>", "", r).strip(): r for r in re.findall(r"<tr>(<th scope=\"row\">.*?)</tr>", PAGE)}
    assert len(rows) == 3
    for name, method in (("Full pipeline", "pipeline"), ("One prompt", "one_prompt"), ("Keyword rules", "rules")):
        cells = re.findall(r"<td>(.*?)</td>", next(v for k, v in rows.items() if k.startswith(name)))
        s = EXTRA[method]
        assert cells[:3] == [percent(s["share_missed"]), " to ".join(percent(x) for x in s["interval"]), percent(s["share_to_person"])]


def test_the_headline_shows_both_numbers_and_the_limit_is_near():
    head = WORDS.index("The pipeline missed 3.5% of restrictions silently and sent 27.2% to a person.")
    assert 0 < WORDS.index("This score belongs to the version before the later checks.") - head < 900
    assert percent(EXTRA["one_prompt"]["caught"] / 1183) in WORDS and percent(EXTRA["pipeline"]["caught"] / 1183) in WORDS
    assert "closure recall" not in WORDS.lower()


def test_the_page_says_what_it_is():
    assert WORDS.count("not an operational aviation tool") >= 2
    assert "No agency, airline, airport, data source or employer endorses it" in WORDS
    for link in ("https://notam-dispatch-checker.vercel.app", "https://github.com/manisa504/notam-dispatch-checker",
                 "https://github.com/Estrellajer/Knots", "https://ourairports.com/data/"):
        assert f'href="{link}"' in PAGE
    assert "reviewed by Manisha" not in PAGE


def test_every_diagram_is_exported_and_shown():
    pages = ET.parse(ROOT / "architecture" / "notam.drawio").getroot().findall("diagram")
    shown = re.findall(r'data-file="(\w+)"', PAGE)
    files = {p.stem for p in (ROOT / "site" / "diagrams").glob("*.webp")}
    assert len(pages) == len(shown) == 8 and set(shown) == files


def test_every_local_file_of_the_page_exists():
    for name in re.findall(r'(?:src|href|poster)="(?!https?:|#)([^"]+)"', PAGE):
        assert (ROOT / "site" / name).is_file(), name


def test_no_private_data_on_the_page():
    for path in (ROOT / "site").rglob("*"):
        if path.suffix in {".html", ".js", ".css", ".vtt"}:
            text = path.read_text()
            assert not re.search(r"[\w.]+@[\w.]+\.\w+|\b\d{12}\b|AKIA|sk_", text), path

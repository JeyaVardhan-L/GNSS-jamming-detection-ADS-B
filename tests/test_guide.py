"""The field guide stays consistent with its data: numbers, figures and links. No network."""

import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAGES = sorted(DOCS.glob("*.html"))


def _guide_data():
    import importlib.util

    spec = importlib.util.spec_from_file_location("guide_data", DOCS.parent / "scripts" / "guide_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_page_numbers_match_guide_json():
    gd = _guide_data()
    numbers = json.loads((DOCS / "assets" / "data" / "guide.json").read_text(encoding="utf-8"))["numbers"]
    assert PAGES
    for page in PAGES:
        html = page.read_text(encoding="utf-8")
        assert gd.fill(html, numbers) == html, f"{page.name}: run python scripts/guide_data.py --fill"


def test_every_figure_has_a_builder():
    js = (DOCS / "assets" / "figures.js").read_text(encoding="utf-8")
    built = set(re.findall(r"figures\.(\w+) = function", js))
    for page in PAGES:
        for name in re.findall(r'data-fig="(\w+)"', page.read_text(encoding="utf-8")):
            assert name in built, f"{page.name}: no figure called {name}"


def test_local_links_exist():
    for page in PAGES:
        for href in re.findall(r'(?:href|src)="([^"#:]+)"', page.read_text(encoding="utf-8")):
            assert (DOCS / href).exists(), f"{page.name}: broken link {href}"


def test_ledger_and_related_work_files_are_complete():
    import json

    data = json.loads((DOCS / "assets" / "data" / "ledger.json").read_text(encoding="utf-8"))
    assert {i["status"] for i in data["items"]} == {"fixed", "gap", "risk"}
    assert all(i["title"] and i["what"] and i["limit"] and i["where"] for i in data["items"])
    assert all(r["name"] and r["read"] for r in data["related"])
    assert any("Not opened" in r["does"] or "Not read" in r["read"] for r in data["related"])  # EUROCONTROL stays flagged


def test_runbook_steps_have_commands_and_expectations():
    import json

    steps = json.loads((DOCS / "assets" / "data" / "runbook.json").read_text(encoding="utf-8"))
    assert len(steps) >= 10 and all(s["cmd"] and s["expect"] and s["cost"] for s in steps)


def test_every_chapter_has_a_figure_and_a_question():
    """Chapters 00 to 22 and the glossary each need at least one interactive figure and one IN/OUT question."""
    own = {"index.html", "source.html", "questions.html"}
    for page in sorted(DOCS.glob("*.html")):
        if page.name in own:
            continue
        html = page.read_text(encoding="utf-8")
        assert 'data-fig="' in html, f"{page.name} has no figure"
        assert 'class="qa' in html, f"{page.name} has no IN/OUT question"

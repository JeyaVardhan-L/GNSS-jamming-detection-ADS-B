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

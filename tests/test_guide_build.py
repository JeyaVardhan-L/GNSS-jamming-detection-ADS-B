"""tools/guide/build.py: the source reader data must match the code, every file needs notes, anchors must still match."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("guide_build", ROOT / "tools" / "guide" / "build.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def test_notes_parse_title_group_and_blocks():
    title, group, blocks = B.parse_notes("@title  T\n@group  G\n\n== def f():\nFirst.\n\nSecond.\n\n== x = 1\nNote\n")
    assert (title, group) == ("T", "G")
    assert blocks == [("def f():", "First.\n\nSecond."), ("x = 1", "Note")]


def test_every_source_file_has_notes_and_every_anchor_matches():
    text, errors = B.build()
    assert errors == []
    assert text.count('"path"') == len(B.source_files())


def test_source_data_is_up_to_date():
    text, _ = B.build()
    assert B.OUT.read_text(encoding="utf-8").replace("\r\n", "\n") == text


def test_blocks_cover_every_line_once(tmp_path):
    errors = []
    entry = B.build_file("src/gnssjam/coverage.py", errors)
    assert not errors
    covered = [n for b in entry["blocks"] for n in range(b["start"], b["end"] + 1)]
    assert covered == list(range(1, len(entry["lines"]) + 1))


def test_a_moved_anchor_is_reported(tmp_path, monkeypatch):
    (tmp_path / "src__gnssjam__db.py.txt").write_text("@title t\n@group g\n\n== no such line\nnote\n", encoding="utf-8")
    monkeypatch.setattr(B, "ANNOTATIONS", tmp_path)
    errors = []
    assert B.build_file("src/gnssjam/db.py", errors) is None
    assert "anchor not found" in errors[0]


def test_a_missing_notes_file_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(B, "ANNOTATIONS", tmp_path)
    errors = []
    assert B.build_file("src/gnssjam/db.py", errors) is None
    assert "no notes file" in errors[0]


def test_questions_point_at_real_code():
    errors = []
    B.check_questions(set(B.source_files()), errors)
    assert errors == []
    assert len(__import__("json").loads(
        (B.QUESTIONS.read_text(encoding="utf-8").split("window.QUESTIONS = ")[1].rstrip().rstrip(";")))) >= 30

from datetime import date

import pytest

from gnssjam import labels

DAYS = [date(2025, 6, 12 + i) for i in range(11)]


def test_incident_file_is_valid():
    rows = labels.read_incidents()
    assert len(rows) >= 10
    assert labels.problems(rows) == []


def test_every_row_has_a_source_and_india_is_aggregate():
    for r in labels.read_incidents():
        assert r["source_url"].startswith("https://") and r["source_title"]
        if r["case_study"] == "india":
            assert r["granularity"] == "aggregate report" and r["confidence"] != "high"


def test_problems_catches_bad_rows():
    good = labels.read_incidents()[0]
    bad = dict(good, id="X", confidence="certain", source_url="", end=None)
    msgs = labels.problems([bad, dict(bad, id="X")])
    assert any("confidence" in m for m in msgs) and any("source URL" in m for m in msgs)
    assert any("end date" in m for m in msgs) and any("duplicated" in m for m in msgs)
    india = dict(good, id="I", case_study="india", granularity="dated+located event")
    assert any("aggregate" in m for m in labels.problems([india]))


def test_columns_are_checked(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("id,name\n1,a\n")
    with pytest.raises(ValueError):
        labels.read_incidents(p)


def test_geometry_and_window():
    rows = {r["id"]: r for r in labels.read_incidents()}
    assert labels.contains(rows["HORMUZ-01"], 26.5, 56.3) and not labels.contains(rows["HORMUZ-01"], 50, 10)
    assert labels.contains(rows["INDIA-AMRITSAR-01"], 31.7, 74.8) and not labels.contains(rows["INDIA-AMRITSAR-01"], 28.5, 77.1)
    assert labels.active_on(rows["HORMUZ-01"], date(2025, 6, 16)) and not labels.active_on(rows["HORMUZ-01"], date(2025, 6, 15))


def test_classify_separates_scored_context_and_outside():
    c = labels.classify(labels.read_incidents(), DAYS)
    assert {"HORMUZ-01", "HORMUZ-02", "HORMUZ-03", "HORMUZ-04"} == set(c["scored"])
    assert "BALTIC-01" in c["outside"] and "DENVER-01" in c["outside"] and "INDIA-DEL-01" in c["outside"]
    assert "INDIA-AMRITSAR-01" in c["context"] or "INDIA-AMRITSAR-01" in c["outside"]


def test_controls_read():
    c = labels.read_controls()
    assert {r["id"] for r in c} >= {"CTRL-US", "CTRL-GERMANY"}

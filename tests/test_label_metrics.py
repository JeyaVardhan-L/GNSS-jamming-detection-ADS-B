from datetime import date

import h3

from gnssjam import label_metrics as M

DAYS = M.window_days()
GULF = h3.latlng_to_cell(26.5, 56.3, 4)   # inside the Gulf boxes
US = h3.latlng_to_cell(39.0, -98.0, 4)    # inside the US control


def series_with(*rows):
    s = {}
    for h, d, pct, n in rows:
        s.setdefault(h, {})[d] = (pct, n)
    return s


def test_detection_time_to_detect_and_control_rate():
    series = series_with(*[(GULF, d, 5.0, 20) for d in DAYS], *[(US, d, 2.0, 30) for d in DAYS])
    flags = {(GULF, date(2025, 6, 15)), (GULF, date(2025, 6, 16)), (US, date(2025, 6, 14))}
    r = M.score(flags, series, DAYS)
    by = {p["id"]: p for p in r["per_incident"]}
    assert by["HORMUZ-01"]["detected"] and by["HORMUZ-01"]["days_from_label_start_to_first_flag"] == -1
    assert not by["HORMUZ-02"]["detected"]  # nothing flagged on 17 June
    assert r["recall"] == 0.25 and r["n_scored"] == 4
    assert r["control_flagged"] == 1 and r["control_measured"] == 11


def test_nothing_flagged_gives_zero_recall_and_zero_alarms():
    series = series_with(*[(US, d, 2.0, 30) for d in DAYS])
    r = M.score(set(), series, DAYS)
    assert r["recall"] == 0.0 and r["control_false_alarm_rate"] == 0.0


def test_out_of_window_labels_are_listed_not_scored():
    r = M.score(set(), {}, DAYS)
    assert "BALTIC-01" in r["outside_data_window"] and "DENVER-01" in r["outside_data_window"]
    assert all(p["id"].startswith("HORMUZ") for p in r["per_incident"])


def test_naive_baseline_flags_only_red_hexes_with_enough_aircraft():
    series = series_with((GULF, DAYS[0], 50.0, 20), (GULF, DAYS[1], 50.0, 2), (GULF, DAYS[2], 3.0, 20))
    assert M.naive_flags(series) == {(GULF, DAYS[0])}

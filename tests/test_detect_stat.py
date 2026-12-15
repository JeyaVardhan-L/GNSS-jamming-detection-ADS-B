from datetime import date, timedelta

from gnssjam.detect_stat import flag_hex_days, group_events


def _series(values, n=20):
    d0 = date(2025, 6, 1)
    return {d0 + timedelta(i): (v, n) for i, v in enumerate(values)}


def test_new_event_flagged_but_persistent_jamming_is_not():
    series = {
        "quiet_then_jam": _series([1, 2, 1, 0, 2, 1, 40]),   # sudden jump on day 7
        "always_jammed": _series([45, 50, 48, 52, 47, 50, 49]),  # the new normal
        "always_quiet": _series([1, 0, 2, 1, 1, 0, 1]),
    }
    flags = flag_hex_days(series)
    assert {f["hex"] for f in flags} == {"quiet_then_jam"}
    assert flags[0]["day"] == date(2025, 6, 7)


def test_too_few_aircraft_is_ignored():
    series = {"tiny": _series([1, 1, 1, 1, 1, 1, 100], n=2)}
    assert flag_hex_days(series) == []


def test_group_events_merges_neighbours():
    import h3
    a = h3.latlng_to_cell(60.0, 25.0, 4)
    b = h3.grid_ring(a, 1)[0]
    far = h3.latlng_to_cell(-30.0, 120.0, 4)
    d = date(2025, 6, 10)
    flags = [{"hex": h, "day": d, "pct_bad": 30, "n_aircraft": 10, "baseline": 1, "z": 9} for h in (a, b, far)]
    pos = {h: h3.cell_to_latlng(h) for h in (a, b, far)}
    sizes = sorted(e["n_hexes"] for e in group_events(flags, pos))
    assert sizes == [1, 2]

from datetime import date, timedelta

import pytest

from gnssjam import detect_stat, trends

D = date(2025, 6, 12)


def test_blocks_split_on_gaps():
    days = [D, D + timedelta(1), D + timedelta(2), D + timedelta(10), D + timedelta(11), D + timedelta(40)]
    assert trends.blocks(days) == [(D, D + timedelta(2)), (D + timedelta(10), D + timedelta(11)), (D + timedelta(40), D + timedelta(40))]


def test_sampled_weeks_count_processed_days_only():
    w = trends.sampled_weeks([date(2025, 6, 9), date(2025, 6, 10), date(2025, 6, 16)])
    assert w == {date(2025, 6, 9): 2, date(2025, 6, 16): 1}


def test_durations_flag_events_at_block_edges():
    blks = [(D, D + timedelta(4))]
    ev = [{"start": D, "end": D + timedelta(1)}, {"start": D + timedelta(2), "end": D + timedelta(2)}]
    out = trends.duration_distribution(ev, blks)
    assert out["days"] == {"1": 1, "2": 1} and out["touching_block_edge"] == 1


def test_calendar_marks_unsampled_not_clean():
    series = {"h": {D: (50.0, 10)}}
    cal = trends.calendar(series, {D}, D - timedelta(1), D + timedelta(1))
    assert [c["state"] for c in cal] == ["unsampled", "processed", "unsampled"]
    assert "red_share" not in cal[0] and cal[1]["red_hexes"] == 1


def _series(gap):
    """A hexagon that is steady at 2% for 7 days, then jumps to 60%, optionally with a 30-day gap before the jump."""
    days = {D + timedelta(i): (2.0, 10) for i in range(7)}
    jump = D + timedelta(7 + gap)
    days[jump] = (60.0, 10)
    return {"h": days}, jump


def test_calendar_baseline_needs_history_that_processed_baseline_can_borrow():
    series, jump = _series(gap=5)  # five unprocessed days between baseline and the jump
    assert detect_stat.flag_hex_days(series, baseline="calendar") == []  # fewer than 3 valid days in the 7 before
    flagged = detect_stat.flag_hex_days(series, baseline="processed")
    assert [f["day"] for f in flagged] == [jump]


def test_processed_baseline_ignores_history_older_than_the_limit():
    series, jump = _series(gap=detect_stat.MAX_BASELINE_GAP + 5)
    assert detect_stat.flag_hex_days(series, baseline="processed") == []


def test_unknown_baseline_mode_is_an_error():
    series, _ = _series(gap=0)
    with pytest.raises(ValueError):
        detect_stat.flag_hex_days(series, baseline="nope")

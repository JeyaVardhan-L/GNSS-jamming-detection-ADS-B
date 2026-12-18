"""Trends over the processed days: events per sampled week, event durations, recurring hotspots, a calendar.

Only days in data/processed/days exist. Days that were never processed are UNSAMPLED, which is not the same as clean, and
every output keeps them apart. At the time of writing the sample is one block of 11 consecutive days (12 to 22 June 2025)
and one single day (5 November 2025), so trends here describe the method and the limits of the sample, not the world.

Baselines: the detector compares a hexagon-day with its own previous days. `detect_stat.baseline_values` offers two versions:
  calendar   previous 7 calendar days that were processed (the default; a gap shortens the baseline)
  processed  previous 7 processed days within 21 days (for sampled blocks with gaps)
`baseline_effect` runs both on the real 11 days and on the same days with two removed to show the difference.

Event durations are censored: an event cannot start before the block starts or end after it ends, so a duration equal to
the block length means "at least this long".

Usage:  python -m gnssjam.trends       (writes docs/assets/data/trends.json)
"""

import json
import math
from collections import defaultdict
from datetime import date, timedelta

import h3

from gnssjam import case_studies, detect_stat, sensitivity
from gnssjam.config import DOCS_DIR, MIN_AIRCRAFT_PER_HEX, RED_PCT
from gnssjam.region_coverage import REGIONS

CAL_START, CAL_END = date(2025, 6, 1), date(2025, 11, 30)
RECURRING_MIN_SHARE = 0.5  # a hexagon counts for a block if it is red on at least this share of the block's days


def blocks(days):
    """Runs of consecutive processed days: [(first, last), ...]."""
    out = []
    for d in sorted(days):
        if out and (d - out[-1][1]).days == 1:
            out[-1][1] = d
        else:
            out.append([d, d])
    return [(a, b) for a, b in out]


def week_start(d):
    return d - timedelta(days=d.weekday())


def sampled_weeks(days):
    """{Monday: number of processed days in that week}."""
    w = defaultdict(int)
    for d in days:
        w[week_start(d)] += 1
    return dict(sorted(w.items()))


def events_per_week(events, days, regions):
    """Per region and week: events starting that week, processed days, and events per processed day."""
    weeks = sampled_weeks(days)
    out = {}
    for name, box in regions.items():
        per = {}
        for wk, nd in weeks.items():
            n = sum(1 for e in events if week_start(e["start"]) == wk and _in(e, box))
            per[wk.isoformat()] = {"events": n, "days": nd, "per_day": round(n / nd, 2)}
        out[name] = per
    return out


def _in(e, box):
    la0, la1, lo0, lo1 = box
    return la0 <= e["lat"] <= la1 and lo0 <= e["lon"] <= lo1


def duration_distribution(events, blks):
    """Histogram of event length in days, with how many touch the edge of a block (so are lower bounds)."""
    hist, censored = defaultdict(int), 0
    for e in events:
        n = (e["end"] - e["start"]).days + 1
        hist[n] += 1
        censored += any(e["start"] == a or e["end"] == b for a, b in blks)
    return {"days": {str(k): v for k, v in sorted(hist.items())}, "events": len(events), "touching_block_edge": censored}


def recurring_hotspots(series, blks, min_aircraft=MIN_AIRCRAFT_PER_HEX, top=15):
    """Hexagons red on at least half the days of a block, counted over blocks. Returns those found in the most blocks."""
    per_hex, red_days = defaultdict(set), defaultdict(int)
    for h, days in series.items():
        for i, (a, b) in enumerate(blks):
            red = sum(days[d][0] > RED_PCT for d in days if a <= d <= b and days[d][1] >= min_aircraft)
            if red >= max(1, math.ceil(RECURRING_MIN_SHARE * ((b - a).days + 1))):
                per_hex[h].add(i)
                red_days[h] += red
    best = sorted(per_hex.items(), key=lambda kv: (-len(kv[1]), -red_days[kv[0]], kv[0]))[:top]
    rows = []
    for h, bs in best:
        la, lo = h3.cell_to_latlng(h)
        rows.append({"hex": h, "blocks": len(bs), "red_days": red_days[h], "lat": round(la, 2), "lon": round(lo, 2), "regions": sensitivity.region_of(h)})
    return {"n_blocks": len(blks), "hexes_in_every_block": sum(len(v) == len(blks) for v in per_hex.values()),
            "hexes_in_any_block": len(per_hex), "top": rows}


def calendar(series, days, start=CAL_START, end=CAL_END):
    """One entry per calendar day: processed or not, and for processed days the share of judged hexagons that are red."""
    out = []
    d = start
    while d <= end:
        if d in days:
            vals = [days_[d] for days_ in series.values() if d in days_ and days_[d][1] >= MIN_AIRCRAFT_PER_HEX]
            red = sum(p > RED_PCT for p, _ in vals)
            out.append({"day": d.isoformat(), "state": "processed", "judged_hexes": len(vals), "red_hexes": red,
                        "red_share": round(100 * red / len(vals), 2) if vals else None})
        else:
            out.append({"day": d.isoformat(), "state": "unsampled"})
        d += timedelta(1)
    return out


def _flags(series, baseline, drop=()):
    s = {h: {d: v for d, v in days.items() if d not in drop} for h, days in series.items()}
    return detect_stat.flag_hex_days(s, baseline=baseline)


def baseline_effect(series, days):
    """Flagged hex-days under both baselines, on the real days and with two inner days removed (to simulate a gap)."""
    ds = sorted(days)
    june = [d for d in ds if d < date(2025, 7, 1)]
    out = {}
    for label, drop in (("all_days", ()), ("two_days_removed", tuple(june[3:5]))):
        out[label] = {"days_removed": [d.isoformat() for d in drop]}
        for mode in ("calendar", "processed"):
            fl = _flags(series, mode, drop)
            out[label][mode] = {"flagged_hex_days": len(fl), "days_with_flags": len({f["day"] for f in fl})}
    return out


def build(days=None):
    days = days or case_studies.processed_days()
    con = sensitivity.load(days)
    series = sensitivity.hex_days(con, 8, 0.5)
    pos = {h: h3.cell_to_latlng(h) for h in series}
    events = [e for e in detect_stat.group_events(detect_stat.flag_hex_days(series), pos) if e["n_hexes"] >= 3]
    blks = blocks(days)
    return {
        "days": [d.isoformat() for d in days],
        "blocks": [{"first": a.isoformat(), "last": b.isoformat(), "days": (b - a).days + 1} for a, b in blks],
        "unsampled_days_in_calendar": sum(1 for c in calendar(series, set(days)) if c["state"] == "unsampled"),
        "calendar": calendar(series, set(days)),
        "events_per_week": events_per_week(events, days, REGIONS),
        "durations": duration_distribution(events, blks),
        "recurring": recurring_hotspots(series, blks),
        "baseline_effect": baseline_effect(series, days),
        "n_events": len(events),
        "note": "Blocks are runs of consecutive processed days. Unsampled days are unknown, not clean.",
    }


if __name__ == "__main__":
    data = build()
    path = DOCS_DIR / "assets" / "data" / "trends.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    print("blocks", data["blocks"])
    print("events", data["n_events"], "durations", data["durations"])
    print("recurring", {k: v for k, v in data["recurring"].items() if k != "top"})
    print("baseline", json.dumps(data["baseline_effect"]))

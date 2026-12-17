"""Score detectors against the labels in data/labels (see docs/LABELS.md).

What can be scored, and what cannot:
    dated+located labels inside the processed days  -> recall and time to detect (per-incident table)
    controls (quiet regions with good coverage)     -> false alarm rate: flagged hex-days / hex-days with enough aircraft
    aggregate labels (EASA, Council, India ...)     -> context only: flag rate in the region against the control rate

The detectors work on whole days, so a label is "detected" when at least one hexagon inside its region is flagged
on its date, and time to detect is in days. Hourly time resolution is not available from these tables.
Only the label's region and date are used, never its type (jamming, spoofing or unknown).
"""

from collections import defaultdict
from datetime import date

import h3

from gnssjam import labels
from gnssjam.config import MIN_AIRCRAFT_PER_HEX, RED_PCT


def _in_box(h, row):
    lat, lon = h3.cell_to_latlng(h)
    return labels.contains(row, lat, lon)


def _ctl_row(c):
    return {"region_kind": "bbox", "lat_min": c["lat_min"], "lat_max": c["lat_max"], "lon_min": c["lon_min"], "lon_max": c["lon_max"]}


def naive_flags(series, min_aircraft=MIN_AIRCRAFT_PER_HEX):
    """Baseline: every hex-day above the map's red level (the gpsjam-style rule, no history)."""
    return {(h, d) for h, days in series.items() for d, (p, n) in days.items() if n >= min_aircraft and p > RED_PCT}


def score(flags, series, days, rows=None, controls=None, min_aircraft=MIN_AIRCRAFT_PER_HEX):
    """Metrics for one set of flagged (hex, day) pairs. `flags` is any collection of such pairs."""
    rows = rows if rows is not None else labels.read_incidents()
    controls = controls if controls is not None else labels.read_controls()
    flags = set(flags)
    by_day = defaultdict(list)
    for h, d in flags:
        by_day[d].append(h)
    kinds = labels.classify(rows, days)
    byid = {r["id"]: r for r in rows}
    per = []
    for i in kinds["scored"]:
        r = byid[i]
        seen = {d: [h for h in by_day.get(d, []) if _in_box(h, r)] for d in days}
        label_days = [d for d in days if labels.active_on(r, d)]
        hit = [d for d in label_days if seen[d]]
        first = next((d for d in days if seen[d]), None)
        per.append({"id": i, "label_days": [d.isoformat() for d in label_days], "detected": bool(hit),
                    "flagged_hexes": max((len(seen[d]) for d in label_days), default=0),
                    "first_flag_day": first.isoformat() if first else None,
                    "days_from_label_start_to_first_flag": (first - r["start"]).days if first else None})
    recall = sum(p["detected"] for p in per) / len(per) if per else None
    ctl = []
    for c in controls:
        box = _ctl_row(c)
        cdays = [d for d in days if c["start"] <= d <= c["end"]]
        measured = sum(1 for h, v in series.items() if _in_box(h, box) for d in cdays if d in v and v[d][1] >= min_aircraft)
        hit = sum(1 for h, d in flags if d in cdays and _in_box(h, box))
        ctl.append({"id": c["id"], "measured_hex_days": measured, "flagged_hex_days": hit,
                    "false_alarm_rate": round(hit / measured, 5) if measured else None})
    m = sum(c["measured_hex_days"] for c in ctl)
    f = sum(c["flagged_hex_days"] for c in ctl)
    context = []
    for i in kinds["context"]:
        r = byid[i]
        measured = sum(1 for h, v in series.items() if _in_box(h, r) for d in days if labels.active_on(r, d) and d in v and v[d][1] >= min_aircraft)
        hit = sum(1 for h, d in flags if labels.active_on(r, d) and _in_box(h, r))
        context.append({"id": i, "measured_hex_days": measured, "flagged_hex_days": hit,
                        "rate": round(hit / measured, 5) if measured else None})
    return {"recall": recall, "n_scored": len(per), "per_incident": per, "controls": ctl,
            "control_false_alarm_rate": round(f / m, 5) if m else None, "control_flagged": f, "control_measured": m,
            "context": context, "outside_data_window": kinds["outside"], "n_flags": len(flags)}


def window_days():
    return [date(2025, 6, 12 + i) for i in range(11)]


def main():
    """Write docs/assets/data/validation.json: per-incident table for the statistical detector, control rates,
    context rates for aggregate labels, and the three detectors side by side."""
    import json

    from gnssjam import compare_ml
    from gnssjam.config import DOCS_DIR
    from gnssjam.detect_stat import flag_hex_days, load_hex_days

    series, _ = load_hex_days()
    days = window_days()
    stat = {(f["hex"], f["day"]) for f in flag_hex_days(series)}
    r = score(stat, series, days)
    rows = labels.read_incidents()
    out = {"n_labels": len(rows), "n_controls": len(labels.read_controls()), "days": [days[0].isoformat(), days[-1].isoformat()],
           "per_incident": r["per_incident"], "controls": r["controls"], "context": r["context"],
           "outside_data_window": r["outside_data_window"], "detectors": compare_ml.compare(series)["label_metrics"]}
    path = DOCS_DIR / "assets" / "data" / "validation.json"
    path.write_text(json.dumps(out, indent=1, default=str), encoding="utf-8", newline="\n")
    print(json.dumps(out["detectors"], indent=1))


if __name__ == "__main__":
    main()

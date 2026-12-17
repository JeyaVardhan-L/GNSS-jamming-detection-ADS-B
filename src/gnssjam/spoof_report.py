"""Summaries of the spoofing scan: where the flags are, compared with quiet control regions.

A hexagon-day is "suspected spoofing" when at least MIN_FLAGGED different aircraft were flagged in it and they
are at least MIN_SHARE of the aircraft heard there. The thresholds are ours and were set by looking at the
control regions, so the control rate below is a check on them, not a measurement of their accuracy.

Usage:  python -m gnssjam.spoof_report     (writes docs/assets/data/spoofing.json)
"""

import json
from collections import defaultdict
from datetime import date

import h3

from gnssjam import db
from gnssjam.config import DOCS_DIR, PROCESSED_DIR
from gnssjam.render import CONTROLS, REGIONS

MIN_FLAGGED = 3
MIN_SHARE = 0.10
BOXES = {**REGIONS, **CONTROLS, "Strait of Hormuz": (50, 22, 60, 29)}  # (lon_min, lat_min, lon_max, lat_max)


def hex_days(days=None):
    """{(day, hex): (n_suspected, n_aircraft, n_jump, n_altitude, n_cluster, n_confident)} from the scan outputs."""
    con = db.connect()
    out = {}
    for p in sorted(PROCESSED_DIR.glob("spoof_20*.parquet")):
        day = date.fromisoformat(p.stem[-10:])
        if days and day not in days:
            continue
        counts = con.execute(
            f"select hex, max(n_suspected) filter (where false), sum(n_jump), sum(n_altitude), sum(n_cluster), sum(n_confident_wrong), "
            f"sum(n_suspected) from '{p.as_posix()}' group by hex").fetchall()
        aircraft = dict(con.execute(
            f"select hex, count(distinct icao) from read_parquet('{(PROCESSED_DIR / f'days/{day}/ac_hex_hour.parquet').as_posix()}') group by hex"
        ).fetchall()) if (PROCESSED_DIR / f"days/{day}/ac_hex_hour.parquet").exists() else {}
        for hx, _, nj, na, nc, ncw, ns in counts:
            out[(day, hx)] = (int(ns), aircraft.get(hx, 0), int(nj), int(na), int(nc), int(ncw))
    return out


def suspected(rec) -> bool:
    """Jump and cluster flags count. The altitude check is reported but not used here: it fired for 22,000
    aircraft-hours in the US control against 400 in the Baltic, so it does not separate quiet from disturbed."""
    n_core, n_air = rec[2] + rec[4], rec[1]
    return n_core >= MIN_FLAGGED and n_air > 0 and n_core / n_air >= MIN_SHARE


def region_table(records):
    rows, per = {}, defaultdict(lambda: [0, 0, 0, set(), 0, 0, 0])
    for (day, hx), rec in records.items():
        lat, lon = h3.cell_to_latlng(hx)
        for name, (x0, y0, x1, y1) in BOXES.items():
            if x0 <= lon <= x1 and y0 <= lat <= y1:
                r = per[name]
                r[0] += rec[0]
                r[1] += int(suspected(rec))
                r[2] += rec[5]
                r[3].add(day)
                r[4] += rec[2]
                r[5] += rec[3]
                r[6] += rec[4]
    for name, (flags, hexdays, conf, days, nj, na, nc) in per.items():
        rows[name] = {"aircraft_flags": flags, "suspected_hex_days": hexdays, "confident_but_wrong_flags": conf, "days": len(days),
                      "jump": nj, "altitude": na, "cluster": nc}
    return rows


def write_demo(records):
    """data/demo/spoofing.parquet: one row per suspected hexagon-day, for the app's separate spoofing layer."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    from gnssjam.config import ROOT

    rows = [(d, h, r[2] + r[4], r[1]) for (d, h), r in sorted(records.items()) if suspected(r)]
    cols = list(zip(*rows)) if rows else [[], [], [], []]
    pq.write_table(pa.table({"day": pa.array(cols[0], pa.date32()), "hex": cols[1], "n_flagged": pa.array(cols[2], pa.int32()),
                             "n_aircraft": pa.array(cols[3], pa.int32())}), ROOT / "data" / "demo" / "spoofing.parquet", compression="zstd")


def main():
    rec = hex_days()
    write_demo(rec)
    table = region_table(rec)
    total = sum(suspected(r) for r in rec.values())
    out = {"min_flagged": MIN_FLAGGED, "min_share": MIN_SHARE, "suspected_hex_days": total, "regions": table,
           "days": sorted({d.isoformat() for d, _ in rec})}
    path = DOCS_DIR / "assets" / "data" / "spoofing.json"
    path.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    for name, r in table.items():
        print(f"{name:42s} jump {r['jump']:5d} cluster {r['cluster']:4d} altitude {r['altitude']:6d}  suspected hex-days {r['suspected_hex_days']:4d}")
    print("all suspected hex-days:", total)


if __name__ == "__main__":
    main()

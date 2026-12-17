"""How much of a region can we actually see? Coverage numbers for named boxes, from the per-day tables.

For each day and box: what share of its res-4 hexagons had no aircraft at all, too few to judge, or enough.

Usage:  python -m gnssjam.region_coverage            (writes docs/assets/data/region_coverage.json)
"""

import json
from datetime import date
from pathlib import Path

import h3

from gnssjam import db
from gnssjam.backfill import DAYS_DIR
from gnssjam.config import DOCS_DIR, H3_RESOLUTION, MIN_AIRCRAFT_PER_HEX

# name: (lat_min, lat_max, lon_min, lon_max). Boxes are ours, drawn for coverage checks only.
REGIONS = {
    "Amritsar / Jammu": (31.0, 33.5, 73.8, 75.8),
    "Delhi IGI": (27.8, 29.4, 76.3, 77.9),
    "Baltic": (54.0, 60.0, 17.0, 28.0),
    "Eastern Mediterranean": (31.0, 36.0, 30.0, 36.0),
    "Black Sea": (41.0, 46.0, 29.0, 41.0),
    "Strait of Hormuz": (24.0, 28.0, 54.0, 58.0),
    "Germany (comparison)": (48.0, 54.0, 7.0, 14.0),
}


def box_cells(box, res=H3_RESOLUTION):
    la0, la1, lo0, lo1 = box
    poly = h3.LatLngPoly([(la0, lo0), (la0, lo1), (la1, lo1), (la1, lo0)])
    return set(h3.h3shape_to_cells(poly, res))


def day_coverage(day_dir: Path, box, min_aircraft=MIN_AIRCRAFT_PER_HEX) -> dict:
    """Coverage of one box on one day, counting distinct aircraft per hexagon over the whole day."""
    cells = box_cells(box)
    rows = db.connect().execute(
        f"select hex, count(distinct icao), sum(n) from read_parquet('{(day_dir / 'ac_hex_hour.parquet').as_posix()}') "
        "group by 1"
    ).fetchall()
    seen = {h: (a, n) for h, a, n in rows if h in cells}
    enough = sum(a >= min_aircraft for a, _ in seen.values())
    return {
        "hexes": len(cells),
        "no_coverage_pct": round(100 * (len(cells) - len(seen)) / len(cells), 1),
        "too_few_pct": round(100 * (len(seen) - enough) / len(cells), 1),
        "judged_pct": round(100 * enough / len(cells), 1),
        "reports": int(sum(n for _, n in seen.values())),
        "median_aircraft_per_seen_hex": sorted(a for a, _ in seen.values())[len(seen) // 2] if seen else 0,
    }


def coverage_table(days_dir: Path = DAYS_DIR, regions=REGIONS) -> dict:
    days = sorted(p for p in days_dir.iterdir() if (p / "ac_hex_hour.parquet").exists())
    return {name: {date.fromisoformat(d.name).isoformat(): day_coverage(d, box) for d in days}
            for name, box in regions.items()}


if __name__ == "__main__":
    table = coverage_table()
    out = DOCS_DIR / "assets" / "data" / "region_coverage.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"regions": {k: list(v) for k, v in REGIONS.items()}, "days": table}, indent=1))
    for name, per_day in table.items():
        for d, c in per_day.items():
            if d in ("2025-06-15", "2025-11-05"):
                print(f"{name:24s} {d}  none {c['no_coverage_pct']:5.1f}%  too few {c['too_few_pct']:5.1f}%  "
                      f"judged {c['judged_pct']:5.1f}%  reports {c['reports']:8d}")
    print("saved", out)

"""Baseline (no ML): bin aircraft reports into H3 hexagons and count degraded aircraft.

Idea (same as gpsjam.org):
  for every hexagon and time window, take the aircraft that flew through it and ask what
  fraction reported degraded navigation accuracy (NACp below a threshold). A high fraction
  over many aircraft means GNSS-band interference is likely, because a single aircraft
  can have a faulty receiver but a dozen different aircraft cannot all be faulty at once.

Usage:  python -m gnssjam.hexbin 2025-06-15
"""

import sys
from collections import Counter
from datetime import date

import h3
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import db
from gnssjam.config import (
    DEGRADED_NACP_BELOW,
    H3_RESOLUTION,
    MIN_AIRCRAFT_PER_HEX,
    MIN_BAD_SHARE,
    PROCESSED_DIR,
    RED_PCT,
    YELLOW_PCT,
)


def _cell_table(con, res):
    """Map each distinct ~2 km lat/lon grid point to an H3 cell (much faster than per report)."""
    pts = con.execute(
        "select distinct round(lat / 0.02)::int as la, round(lon / 0.02)::int as lo from t"
    ).fetchnumpy()
    cells = [h3.latlng_to_cell(a * 0.02, b * 0.02, res) for a, b in zip(pts["la"], pts["lo"])]
    return pa.table({"la": pts["la"], "lo": pts["lo"], "hex": cells})


def aggregate(path, res=H3_RESOLUTION, grain="day", nacp_below=DEGRADED_NACP_BELOW,
              min_bad_share=MIN_BAD_SHARE, extra_where="true"):
    """Return a DuckDB relation with one row per (time window, hex).

    grain: "day" or "hour" (the time window; hours are used for event detection later).
    Columns: t, hex, n_aircraft, n_bad, pct_bad, n_reports, lat, lon, cls
    """
    con = db.connect()
    # Only airborne reports that actually carry a NACp value.
    con.execute(
        f"create view t as select ts, icao, lat, lon, alt_baro_ft, nac_p from read_parquet('{path}') "
        f"where not on_ground and nac_p is not null and lat is not null and ({extra_where})"
    )
    con.register("cells", _cell_table(con, res))
    trunc = "hour" if grain == "hour" else "day"
    # Step 1: per aircraft per window per hex, share of reports that are degraded.
    # Step 2: per window per hex, count aircraft and how many are mostly degraded.
    sql = f"""
    with per_ac as (
        select date_trunc('{trunc}', ts) as t, c.hex, icao,
               avg((nac_p < {nacp_below})::int) as bad_share, count(*) as n
        from t join cells c on round(t.lat / 0.02)::int = c.la and round(t.lon / 0.02)::int = c.lo
        group by 1, 2, 3
    )
    select t, hex, count(*) as n_aircraft,
           sum((bad_share >= {min_bad_share})::int) as n_bad,
           100.0 * sum((bad_share >= {min_bad_share})::int) / count(*) as pct_bad,
           sum(n) as n_reports
    from per_ac group by 1, 2
    """
    df = con.execute(sql).fetchnumpy()
    lat, lon = zip(*[h3.cell_to_latlng(h) for h in df["hex"]]) if len(df["hex"]) else ([], [])
    df["lat"], df["lon"] = np.array(lat), np.array(lon)
    return df


def classify(pct_bad, n_aircraft):
    """gpsjam-style colour class; hexes with too few aircraft are 'unknown'."""
    if n_aircraft < MIN_AIRCRAFT_PER_HEX:
        return "unknown"
    return "red" if pct_bad > RED_PCT else "yellow" if pct_bad > YELLOW_PCT else "green"


def day_table(day: date, clean=False, **kw):
    """Daily hex table for one processed day, as a pyarrow Table with a 'cls' column.

    clean=True drops aircraft that gnssjam.noise judged 'faulty' (bad even when their neighbours are fine).
    """
    f = (PROCESSED_DIR / f"adsb_{day:%Y-%m-%d}.parquet").as_posix()
    if clean:
        ac = (PROCESSED_DIR / f"aircraft_{day:%Y-%m-%d}.parquet").as_posix()
        kw["extra_where"] = f"icao not in (select icao from read_parquet('{ac}') where verdict = 'faulty')"
    df = aggregate(f, grain="day", **kw)
    df["cls"] = np.array([classify(p, n) for p, n in zip(df["pct_bad"], df["n_aircraft"])])
    return pa.table(df)


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1])
    clean = "--clean" in sys.argv  # needs `python -m gnssjam.noise <date>` first
    tbl = day_table(d, clean=clean)
    out = PROCESSED_DIR / f"hex_day{'_clean' if clean else ''}_{d:%Y-%m-%d}.parquet"
    import pyarrow.parquet as pq
    pq.write_table(tbl, out)
    df = tbl.to_pandas() if False else tbl.to_pydict()
    from collections import Counter
    print("hexes:", len(df["hex"]), Counter(df["cls"]))
    top = sorted(zip(df["pct_bad"], df["n_aircraft"], df["lat"], df["lon"]), reverse=True)
    print("worst hexes with >= 5 aircraft (pct_bad, n_aircraft, lat, lon):")
    for r in [x for x in top if x[1] >= MIN_AIRCRAFT_PER_HEX][:12]:
        print(f"  {r[0]:5.1f}%  n={r[1]:4d}  ({r[2]:.2f}, {r[3]:.2f})")
    print("saved", out)

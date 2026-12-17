"""Run the spoofing checks over a whole day of one-minute reports and keep compact summaries.

Per hexagon and hour it stores how many distinct aircraft were flagged by each check. It also keeps a small
sample of example tracks. Raw archives are deleted after processing, so this runs on the one-minute tables
(`data/processed/adsb_<date>.parquet`, or the points file during a backfill).

The checks here are the same ones as spoofing.py, written as SQL so they run on millions of rows:

    jump       consecutive trusted reports at most 300 s apart, 10 to 3,000 km apart, and faster than
               1,000 kt or more than 300 kt away from the reported ground speed (above 600 kt)
    altitude   median (GNSS minus barometric altitude) of an aircraft in a hexagon-hour and 3,000 ft band differs
               from that group's median by more than 1,000 ft, with at least 6 aircraft in the group
    cluster    at least 5 aircraft within the same 0.01 degree cell (about 1 km) in the same minute, airborne
    confident  any of the above while the aircraft reports NACp of 8 or more

Rings are only tested in the unit tests: they need many victims at once and the one-minute data rarely has them.
With one-minute steps a jump needs more than 31 km per step, so short spoofing offsets stay invisible. The full
resolution transition and jump tables from the backfill see more.

Usage:  python -m gnssjam.spoof_scan            (all days in data/processed, writes data/processed/spoof_<date>.parquet)
"""

import sys
from datetime import date

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import db
from gnssjam.config import DEGRADED_NACP_BELOW, H3_RESOLUTION, PROCESSED_DIR
from gnssjam.hexbin import _cell_table
from gnssjam.spoofing import (
    ALT_DIVERGE_FT,
    CLUSTER_MIN_AIRCRAFT,
    MAX_JUMP_KM,
    MAX_PLAUSIBLE_KT,
    MAX_STEP_S,
    MIN_JUMP_KM,
    MIN_PEERS,
    PLACEHOLDER_ICAOS,
    SPEED_MISMATCH_KT,
    TRUSTED_SOURCES,
)

TRUSTED = ", ".join(f"'{s}'" for s in sorted(TRUSTED_SOURCES))
PLACEHOLDERS = ", ".join(f"'{s}'" for s in sorted(PLACEHOLDER_ICAOS))
EXAMPLES = 20
BAND_FT = 3000  # neighbours must fly within the same 3,000 ft band: the GNSS-minus-barometric gap grows with height


def scan(points_path, res=H3_RESOLUTION):
    """Return (hex_hour table, examples table) for one day of one-minute reports."""
    con = db.connect()
    con.execute(f"create view p as select * from read_parquet('{points_path}') where not on_ground and lat is not null")
    con.register("cells", _cell_table_for(con, res))
    km = ("12742 * asin(sqrt(least(1.0, pow(sin(radians(lat - plat) / 2), 2) + cos(radians(lat)) * cos(radians(plat))"
          " * pow(sin(radians(lon - plon) / 2), 2))))")
    con.execute(f"""
    create table jumps as
    with s as (
      select ts, icao, lat, lon, gs_kt, nac_p, lag(ts) over w pts, lag(lat) over w plat, lag(lon) over w plon
      from p where source in ({TRUSTED}) and icao not in ({PLACEHOLDERS}) window w as (partition by icao order by ts)),
    k as (select *, {km} as km, epoch(ts) - epoch(pts) as dt from s where pts is not null)
    select ts, icao, lat, lon, plat, plon, km, dt, km / 1.852 / (dt / 3600.0) as kt, gs_kt, nac_p from k
    where dt between 1 and {MAX_STEP_S} and km between {MIN_JUMP_KM} and {MAX_JUMP_KM}
      and (km / 1.852 / (dt / 3600.0) > {MAX_PLAUSIBLE_KT}
           or (km / 1.852 / (dt / 3600.0) > 600 and abs(km / 1.852 / (dt / 3600.0) - gs_kt) > {SPEED_MISMATCH_KT}))""")
    con.execute(f"""
    create table ac_hr as
    select date_trunc('hour', ts) hr, c.hex, icao, floor(alt_baro_ft / {BAND_FT})::int band, max(nac_p) max_nacp,
           median(alt_geom_ft - alt_baro_ft) diff
    from p join cells c on round(p.lat/0.02)::int = c.la and round(p.lon/0.02)::int = c.lo
    where alt_baro_ft is not null and alt_geom_ft is not null
    group by 1, 2, 3, 4""")
    con.execute(f"""
    create table alt_flag as
    select a.hr, a.hex, a.icao, a.max_nacp from ac_hr a
    join (select hr, hex, band, median(diff) med, count(distinct icao) n from ac_hr group by 1, 2, 3) m using (hr, hex, band)
    where m.n > {MIN_PEERS} and abs(a.diff - m.med) > {ALT_DIVERGE_FT}""")
    con.execute(f"""
    create table clus as
    select date_trunc('hour', ts) hr, round(lat/0.02)::int la, round(lon/0.02)::int lo, round(lat/0.01)::int la1, round(lon/0.01)::int lo1,
           epoch(ts)::bigint // 60 as mn, count(distinct icao) n, list(distinct icao) icaos
    from p group by all having count(distinct icao) >= {CLUSTER_MIN_AIRCRAFT}""")
    con.execute("""
    create table clus_ac as
    select hr, la, lo, unnest(icaos) icao from clus""")
    con.execute("""
    create table flagged as
    select hr, hex, icao, 'jump' check_name, nac_p >= %d as confident
    from (select date_trunc('hour', j.ts) hr, c.hex, j.icao, j.nac_p
          from jumps j join cells c on round(j.lat/0.02)::int = c.la and round(j.lon/0.02)::int = c.lo)
    union all select hr, hex, icao, 'altitude', max_nacp >= %d from alt_flag
    union all select ca.hr, c.hex, ca.icao, 'cluster', true
              from clus_ac ca join cells c on ca.la = c.la and ca.lo = c.lo""" % (DEGRADED_NACP_BELOW, DEGRADED_NACP_BELOW))
    table = con.execute("""
    select f.hr as hour, f.hex, count(distinct f.icao) filter (where check_name = 'jump') n_jump,
           count(distinct f.icao) filter (where check_name = 'altitude') n_altitude,
           count(distinct f.icao) filter (where check_name = 'cluster') n_cluster,
           count(distinct f.icao) filter (where confident) n_confident_wrong,
           count(distinct f.icao) n_suspected
    from flagged f group by 1, 2 order by 1, 2""").to_arrow_table()
    top = con.execute(f"""
    select j.icao, j.ts, j.lat, j.lon, j.plat, j.plon, round(j.km, 1) km, round(j.dt) dt_s, round(j.kt) implied_kt, j.gs_kt, j.nac_p
    from jumps j order by j.kt desc limit {EXAMPLES}""").to_arrow_table()
    return table, top


def _cell_table_for(con, res):
    con.execute("create view t as select lat, lon from p")
    return _cell_table(con, res)


def scan_day(day: date, out_dir=PROCESSED_DIR):
    path = out_dir / f"adsb_{day}.parquet"
    table, examples = scan(path.as_posix())
    pq.write_table(table, out_dir / f"spoof_{day}.parquet", compression="zstd")
    pq.write_table(examples, out_dir / f"spoof_examples_{day}.parquet", compression="zstd")
    return table.num_rows, int(pa.compute.sum(table["n_suspected"]).as_py() or 0)


if __name__ == "__main__":
    days = sorted(date.fromisoformat(p.stem[-10:]) for p in PROCESSED_DIR.glob("adsb_*.parquet"))
    for d in days:
        rows, flagged = scan_day(d)
        print(d, rows, "hex-hours with a flag;", flagged, "aircraft flags", flush=True)
    sys.exit(0)

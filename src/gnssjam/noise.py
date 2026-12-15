"""Noise filtering: separate faulty transponders from real regional interference.

Problem: a single aircraft with a broken GNSS receiver or an old transponder can report bad
NACp for the whole flight, everywhere. If it circles in a sparse hex it can paint a fake hotspot.

Key idea: real interference is SPATIAL. Every aircraft in the affected area suffers at once and
recovers when it leaves. A faulty transponder is bad even where its neighbours are fine.

For each aircraft we therefore compare its own reports with its "peers": the other aircraft in the
same hex and hour (leave-one-out, so it never votes on itself).

    bad_share   = fraction of the aircraft's reports with NACp < threshold
    peer_rate   = average degraded rate of the OTHER aircraft in the cells it flew through

    faulty  <=>  bad_share high  AND  peer_rate low  (bad while the neighbours are fine)
    regional <=> bad_share high  AND  peer_rate high (bad together with the neighbours)

Usage:  python -m gnssjam.noise 2025-06-15
"""

import sys
from datetime import date

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam.config import DEGRADED_NACP_BELOW, H3_RESOLUTION, PROCESSED_DIR
from gnssjam.hexbin import _cell_table

MIN_REPORTS = 20        # need enough evidence about an aircraft
MIN_PEER_REPORTS = 10   # ... and enough reports in cells that had peers to compare against
MIN_PEERS = 3           # a cell needs at least this many OTHER aircraft to be a fair reference
FAULTY_BAD_SHARE = 0.6  # aircraft is bad in at least 60% of its reports
FAULTY_PEER_RATE = 0.10 # ... while peers are bad in at most 10% of theirs


def aircraft_stats(path, nacp_below=DEGRADED_NACP_BELOW, res=H3_RESOLUTION):
    """One row per aircraft: reports, bad_share, peer_rate, n_hexes, version, verdict."""
    con = duckdb.connect()
    con.execute(
        f"create view t as select date_trunc('hour', ts) as hr, icao, lat, lon, nac_p, adsb_version "
        f"from read_parquet('{path}') where not on_ground and nac_p is not null"
    )
    con.register("cells", _cell_table(con, res))
    con.execute(f"""
        create table rep as
        select hr, c.hex, icao, (nac_p < {nacp_below})::int as bad, adsb_version
        from t join cells c on round(t.lat/0.02)::int = c.la and round(t.lon/0.02)::int = c.lo""")
    con.execute("""
        create table cell as
        select hr, hex, count(*) n, sum(bad) nbad, count(distinct icao) n_ac from rep group by 1, 2""")
    con.execute("""
        create table ac_cell as
        select hr, hex, icao, count(*) n_a, sum(bad) bad_a from rep group by 1, 2, 3""")
    sql = f"""
        select a.icao,
               sum(a.n_a) as reports,
               sum(a.bad_a) * 1.0 / sum(a.n_a) as bad_share,
               count(distinct a.hex) as n_hexes,
               -- peers = everyone else in the same hex-hour (leave-one-out)
               sum(case when c.n_ac - 1 >= {MIN_PEERS} then a.n_a end) as peer_reports,
               sum(case when c.n_ac - 1 >= {MIN_PEERS}
                        then a.n_a * (c.nbad - a.bad_a) * 1.0 / (c.n - a.n_a) end)
                 / nullif(sum(case when c.n_ac - 1 >= {MIN_PEERS} then a.n_a end), 0) as peer_rate
        from ac_cell a join cell c using (hr, hex) group by 1"""
    con.execute(f"""
        create table stats as
        select s.*, v.version from ({sql}) s
        left join (select icao, mode(adsb_version) as version from rep group by 1) v using (icao)""")
    con.execute(f"""
        create table verdict as
        select *, case
            when reports < {MIN_REPORTS} then 'too_few_reports'
            when bad_share < {FAULTY_BAD_SHARE} then 'ok'
            when coalesce(peer_reports, 0) < {MIN_PEER_REPORTS} then 'bad_unverifiable'
            when peer_rate <= {FAULTY_PEER_RATE} then 'faulty'
            else 'regional' end as verdict
        from stats""")
    return con.sql("select * from verdict").to_arrow_table()


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1])
    src = (PROCESSED_DIR / f"adsb_{d:%Y-%m-%d}.parquet").as_posix()
    tbl = aircraft_stats(src)
    out = PROCESSED_DIR / f"aircraft_{d:%Y-%m-%d}.parquet"
    pq.write_table(tbl, out)
    con = duckdb.connect()
    con.register("v", tbl)
    print(con.sql("select verdict, count(*) n, round(avg(bad_share),2) bad_share, round(avg(peer_rate),3) peer_rate, "
                  "round(avg((version=0)::int),2) share_adsb_v0 from v group by 1 order by 2 desc"))
    print("saved", out)

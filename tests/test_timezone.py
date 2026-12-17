"""Regression test: results must not depend on the computer's time zone."""

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import db, hexbin


def test_one_utc_day_is_one_window(tmp_path):
    day = 1_749_945_600  # 2025-06-15 00:00 UTC
    times = [day + 3600, day + 20 * 3600]  # 01:00 and 20:00 UTC: different dates in IST
    n = len(times)
    tbl = pa.table({"ts": pa.array(times, pa.timestamp("s", tz="UTC")), "icao": ["a"] * n, "lat": [50.0] * n,
                    "lon": [10.0] * n, "alt_baro_ft": [30000] * n, "on_ground": [False] * n,
                    "nac_p": pa.array([9] * n, pa.int8())})
    pq.write_table(tbl, tmp_path / "d.parquet")
    out = hexbin.aggregate((tmp_path / "d.parquet").as_posix(), grain="day")
    assert len(out["hex"]) == 1 and out["n_reports"][0] == 2
    assert db.connect().execute("select current_setting('TimeZone')").fetchone()[0] == "UTC"

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam.noise import aircraft_stats


def test_faulty_vs_regional(tmp_path):
    """One aircraft is bad while five neighbours are fine -> faulty.
    In a second area everyone is bad together -> regional."""
    rows = []
    t0 = 1_749_945_600
    for minute in range(30):
        ts = t0 + 60 * minute
        # Area A (near 50N,10E): five healthy aircraft + one faulty one
        for k in range(5):
            rows.append((ts, f"ok{k}", 50.0, 10.0, 10))
        rows.append((ts, "broken", 50.0, 10.0, 0))
        # Area B (near 30N,40E): six aircraft, all degraded (interference)
        for k in range(6):
            rows.append((ts, f"jam{k}", 30.0, 40.0, 0))
    cols = list(zip(*rows))
    tbl = pa.table({
        "ts": pa.array([r * 10**6 for r in cols[0]], pa.timestamp("us", tz="UTC")),
        "icao": cols[1], "lat": cols[2], "lon": cols[3], "nac_p": pa.array(cols[4], pa.int8()),
        "on_ground": [False] * len(rows), "adsb_version": pa.array([2] * len(rows), pa.int8()),
    })
    path = tmp_path / "d.parquet"
    pq.write_table(tbl, path)
    res = {r["icao"]: r["verdict"] for r in aircraft_stats(path.as_posix()).to_pylist()}
    assert res["broken"] == "faulty"
    assert res["ok0"] == "ok"
    assert res["jam0"] == "regional"

"""spoof_scan on a tiny synthetic day: one teleporting aircraft, one cluster, quiet traffic."""

from datetime import date, datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import spoof_report, spoof_scan


def _rows():
    t0 = datetime(2025, 6, 15, 10, 0, tzinfo=timezone.utc)
    rows = []

    def add(i, icao, lat, lon, nacp=10, alt=30000, geom=30200, src="adsb_icao", gs=450.0):
        rows.append(dict(ts=t0 + timedelta(seconds=60 * i), icao=icao, lat=lat, lon=lon, alt_baro_ft=alt, alt_geom_ft=geom,
                         gs_kt=gs, on_ground=False, nic=8, nac_p=nacp, nic_baro=1, sil=3, adsb_version=2, source=src))

    for i in range(10):  # steady aircraft, then a jump of 2 degrees north at step 5
        add(i, "tele01", 50.0 + (2.0 if i >= 5 else 0), 10.0 + 0.1 * i)
    for i in range(10):  # a shared test address 'flying' between continents is not spoofing
        add(i, "123456", 10.0 + (50.0 if i % 2 else 0), 100.0)
    for k in range(8):  # quiet neighbours
        for i in range(10):
            add(i, f"quiet{k}", 40.0 + k, 20.0 + 0.1 * i)
    for k in range(6):  # six aircraft reporting one spot at the same minute
        add(3, f"clust{k}", 30.0, 35.0)
    return rows


def test_scan_finds_the_jump_and_the_cluster(tmp_path):
    p = tmp_path / "adsb_2025-06-15.parquet"
    rows = _rows()
    cols = {k: [r[k] for r in rows] for k in rows[0]}
    schema = pa.schema([("ts", pa.timestamp("us", tz="UTC")), ("icao", pa.string()), ("lat", pa.float32()), ("lon", pa.float32()),
                        ("alt_baro_ft", pa.int32()), ("alt_geom_ft", pa.int32()), ("gs_kt", pa.float32()), ("on_ground", pa.bool_()),
                        ("nic", pa.int8()), ("nac_p", pa.int8()), ("nic_baro", pa.int8()), ("sil", pa.int8()),
                        ("adsb_version", pa.int8()), ("source", pa.string())])
    pq.write_table(pa.table(cols, schema=schema), p)
    table, examples = spoof_scan.scan(p.as_posix())
    d = table.to_pydict()
    assert sum(d["n_jump"]) == 1 and sum(d["n_cluster"]) == 6
    assert sum(d["n_confident_wrong"]) == 7  # both report NACp 10
    assert examples.num_rows == 1 and examples.to_pydict()["icao"] == ["tele01"]


def test_suspected_needs_enough_aircraft_and_share():
    # (n_suspected, n_aircraft, jump, altitude, cluster, confident)
    assert spoof_report.suspected((5, 20, 5, 0, 0, 5))
    assert not spoof_report.suspected((2, 5, 2, 0, 0, 2))      # too few flagged
    assert not spoof_report.suspected((3, 100, 3, 0, 0, 3))    # too small a share
    assert not spoof_report.suspected((400, 400, 0, 400, 0, 400))  # altitude alone does not count


def test_write_demo_keeps_only_suspected(tmp_path, monkeypatch):
    import pyarrow.parquet as pq

    from gnssjam import config

    (tmp_path / "data" / "demo").mkdir(parents=True)
    monkeypatch.setattr(config, "ROOT", tmp_path)
    d = date(2025, 6, 15)
    spoof_report.write_demo({(d, "h1"): (5, 20, 5, 0, 0, 5), (d, "h2"): (1, 50, 1, 0, 0, 1)})
    t = pq.read_table(tmp_path / "data" / "demo" / "spoofing.parquet").to_pydict()
    assert t["hex"] == ["h1"] and t["n_flagged"] == [5]

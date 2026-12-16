import gzip
import io
import json
import shutil
import tarfile
from collections import namedtuple
from datetime import date

import pyarrow.parquet as pq
import requests

from gnssjam import backfill
from gnssjam.extract import extract_trace

DAY = date(2025, 6, 15)
T0 = 1_749_945_600.0  # 2025-06-15 00:00 UTC


def _trace(icao, points):
    return gzip.compress(json.dumps({"icao": icao, "timestamp": T0, "trace": points}).encode())


def _pt(t, lat, lon, nac=None):
    det = None if nac is None else {"nac_p": nac, "nic": 8, "version": 2}
    return [t, lat, lon, 30000, 450, 90, 0, 0, det, "adsb_icao", 30200]


def test_extract_finds_transitions_and_jumps():
    raw = _trace("abc", [_pt(0, 50, 10, nac=9), _pt(30, 50, 10.05), _pt(60, 50, 10.1, nac=0),
                         _pt(90, 50, 10.15), _pt(120, 50, 10.2, nac=9), _pt(150, 52, 14)])
    points, transitions, jumps = extract_trace(raw, T0, T0 + 86400)
    assert [t[2] for t in transitions] == ["lost", "recovered"]
    assert len(jumps) == 1 and jumps[0][7] > 1200
    assert len(points) == 3  # one per minute


def _fake_download(day, raw_dir, instance="prod"):
    folder = raw_dir / f"{day:%Y.%m.%d}"
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(folder / "x.tar", "w") as tar:
        for i in range(6):
            data = _trace(f"a{i}", [_pt(10, 50, 10, nac=0 if i < 3 else 10), _pt(70, 50, 10.05)])
            info = tarfile.TarInfo(f"./traces/{i:02d}/trace_full_a{i}.json")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return folder


def _paths(tmp_path):
    return {"raw_dir": tmp_path / "raw", "days_dir": tmp_path / "days", "log": tmp_path / "log.csv"}


def test_run_processes_deletes_raw_and_resumes(tmp_path):
    p = _paths(tmp_path)
    res = backfill.run([DAY], download=_fake_download, workers=1, min_free_gb=0, **p)
    assert res == [(DAY, "ok")]
    hh = pq.read_table(p["days_dir"] / "2025-06-15" / "hex_hour.parquet").to_pylist()
    assert sum(r["n_aircraft"] for r in hh) == 6 and sum(r["n_bad"] for r in hh) == 3
    assert not list(p["raw_dir"].glob("*.*.*"))  # raw day removed
    assert backfill.run([DAY], download=_fake_download, workers=1, min_free_gb=0, **p) == []  # resume: skipped
    shutil.rmtree(p["days_dir"] / "2025-06-15")  # output lost -> the day is done again
    assert backfill.run([DAY], download=_fake_download, workers=1, min_free_gb=0, **p) == [(DAY, "ok")]


def test_disk_guard_stops_before_downloading(tmp_path, monkeypatch):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(backfill.shutil, "disk_usage", lambda _: usage(100e9, 95e9, 5e9))

    def must_not_run(*a, **k):
        raise AssertionError("downloaded despite low disk")

    p = _paths(tmp_path)
    assert backfill.run([DAY, date(2025, 6, 16)], download=must_not_run, **p) == [(DAY, "low_disk")]
    assert backfill.read_log(p["log"])[DAY]["status"] == "low_disk"


def test_missing_day_is_logged_and_not_retried(tmp_path):
    def gone(day, raw_dir, instance="prod"):
        r = requests.Response()
        r.status_code = 404
        raise requests.HTTPError(response=r)

    p = _paths(tmp_path)
    assert backfill.run([DAY], download=gone, min_free_gb=0, **p) == [(DAY, "missing")]
    assert backfill.run([DAY], download=gone, min_free_gb=0, **p) == []
    assert backfill.run([DAY], download=gone, min_free_gb=0, retry_missing=True, **p) == [(DAY, "missing")]


def test_day_list_expands_ranges(tmp_path):
    f = tmp_path / "d.txt"
    f.write_text("# c\n2025-06-12..2025-06-14  # block\n2025-06-13\n2025-01-01\n")
    assert backfill.read_day_list(f) == [date(2025, 6, 12), date(2025, 6, 13), date(2025, 6, 14), date(2025, 1, 1)]


def test_repo_day_list_is_valid():
    days = backfill.read_day_list(backfill.DATA_DIR.parent / "scripts" / "backfill_days.txt")
    assert len(days) > 100


def test_fold_existing_then_full_backfill_replaces_it(tmp_path):
    import pyarrow as pa

    processed, p = tmp_path / "proc", _paths(tmp_path)
    processed.mkdir()
    cols = {"ts": pa.array([int(T0) + 10], pa.timestamp("s", tz="UTC")), "icao": ["a"], "lat": [50.0], "lon": [10.0],
            "alt_baro_ft": [30000], "alt_geom_ft": [30200], "on_ground": [False], "nac_p": pa.array([9], pa.int8()),
            "adsb_version": pa.array([2], pa.int8())}
    pq.write_table(pa.table(cols), processed / "adsb_2025-06-15.parquet")
    assert backfill.fold_existing(processed, p["days_dir"], p["log"]) == [DAY]
    assert backfill.read_log(p["log"])[DAY]["status"] == "from_points"
    assert backfill.run([DAY], download=_fake_download, workers=1, min_free_gb=0, **p) == [(DAY, "ok")]

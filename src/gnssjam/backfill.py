"""Process many days, one at a time, keeping only small per-day tables.

For each day:  check free disk  ->  download the day's archive  ->  stream it (never unpacked)  ->
write per-day tables  ->  delete the raw archive  ->  append a line to data/backfill_log.csv.

Never more than one raw day is on disk. Days logged "ok" are skipped, so the job can be stopped and restarted.

Per-day output in data/processed/days/<date>/:
    ac_hex_hour.parquet  per aircraft, hex and hour: report counts below NACp 6..10, GNSS-minus-barometric
                         altitude. Enough to redo the noise filter, hex tables and threshold sweeps.
    hex_hour.parquet     per hex and hour at the default thresholds
    transitions.parquet  integrity lost / recovered points (for localisation)
    jumps.parquet        impossible position jumps (for spoofing checks)
"""

import csv
import re
import shutil
import tarfile
import time
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import h3
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from gnssjam import db
from gnssjam.config import DATA_DIR, DEGRADED_NACP_BELOW, H3_RESOLUTION, MIN_BAD_SHARE, PROCESSED_DIR, RAW_DIR
from gnssjam.download import download_day
from gnssjam.extract import extract_trace
from gnssjam.parse import ChainReader, _batches

LOG = DATA_DIR / "backfill_log.csv"
DAYS_DIR = PROCESSED_DIR / "days"
MIN_FREE_GB = 15.0  # a raw day is up to ~4 GB, temporary tables ~1 GB; keep a wide margin
FIELDS = ["date", "status", "raw_mb", "seconds", "rows", "output_mb", "finished_at", "note"]
NACP_CUTS = (6, 7, 8, 9, 10)

TS = pa.timestamp("s", tz="UTC")
POINTS = pa.schema([("ts", TS), ("icao", pa.string()), ("lat", pa.float32()), ("lon", pa.float32()),
                    ("alt_baro_ft", pa.int32()), ("alt_geom_ft", pa.int32()), ("on_ground", pa.bool_()),
                    ("nac_p", pa.int8()), ("adsb_version", pa.int8())])
TRANSITIONS = pa.schema([("ts", TS), ("icao", pa.string()), ("kind", pa.string()), ("lat", pa.float32()),
                         ("lon", pa.float32()), ("alt_baro_ft", pa.int32()), ("prev_ts", TS), ("prev_lat", pa.float32()),
                         ("prev_lon", pa.float32()), ("nac_before", pa.int8()), ("nac_after", pa.int8())])
JUMPS = pa.schema([("ts", TS), ("icao", pa.string()), ("lat0", pa.float32()), ("lon0", pa.float32()), ("lat1", pa.float32()),
                   ("lon1", pa.float32()), ("dt_s", pa.float32()), ("implied_kt", pa.float32()), ("gs_kt", pa.float32()),
                   ("nac_p", pa.int8()), ("nic", pa.int8()), ("source", pa.string())])


def read_log(log: Path = LOG) -> dict:
    """{date: last logged row}."""
    if not log.exists():
        return {}
    with open(log, newline="") as f:
        return {date.fromisoformat(r["date"]): r for r in csv.DictReader(f)}


def append_log(row: dict, log: Path = LOG) -> None:
    log.parent.mkdir(parents=True, exist_ok=True)
    new = not log.exists()
    with open(log, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def free_gb(path: Path) -> float:
    path.mkdir(parents=True, exist_ok=True)
    return shutil.disk_usage(path).free / 1e9


def is_done(day: date, log_rows: dict, days_dir: Path = DAYS_DIR, retry_missing: bool = False) -> bool:
    row = log_rows.get(day)
    if row is None:
        return False
    if row["status"] == "ok":
        return (days_dir / day.isoformat() / "ac_hex_hour.parquet").exists()
    return row["status"] == "missing" and not retry_missing


def read_day_list(path: Path) -> list:
    """Lines are `YYYY-MM-DD` or `YYYY-MM-DD..YYYY-MM-DD`; # starts a comment. Order is priority order."""
    days = []
    for line in Path(path).read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"(\d{4}-\d\d-\d\d)(?:\.\.(\d{4}-\d\d-\d\d))?", line)
        if not m:
            raise ValueError(f"bad line in day list: {line!r}")
        a = date.fromisoformat(m[1])
        b = date.fromisoformat(m[2] or m[1])
        days += [a + timedelta(i) for i in range((b - a).days + 1)]
    return list(dict.fromkeys(days))


def clean_raw(raw_dir: Path = RAW_DIR, keep: date | None = None) -> None:
    """Delete downloaded day folders (YYYY.MM.DD), for example leftovers from an interrupted run."""
    if not raw_dir.exists():
        return
    for p in raw_dir.iterdir():
        if p.is_dir() and re.fullmatch(r"\d{4}\.\d\d\.\d\d", p.name) and (keep is None or p.name != f"{keep:%Y.%m.%d}"):
            shutil.rmtree(p)


def _work(args):
    batch, t_min, t_max = args
    out = ([], [], [])
    for raw in batch:
        try:
            res = extract_trace(raw, t_min, t_max)
        except (ValueError, KeyError, IndexError, TypeError, OSError):
            continue  # one damaged aircraft file should not lose the day
        for acc, rows in zip(out, res):
            acc.extend(rows)
    return out


def _table(rows, schema):
    cols = list(zip(*rows)) if rows else [[] for _ in schema]
    return pa.table({f.name: pa.array(c, f.type) for f, c in zip(schema, cols)}, schema=schema)


def aggregate(points_path: Path, out_dir: Path, res: int = H3_RESOLUTION) -> int:
    """points -> ac_hex_hour.parquet and hex_hour.parquet. Returns the number of ac_hex_hour rows."""
    con = db.connect()
    con.execute(f"create view t as select * from read_parquet('{points_path.as_posix()}') "
                "where not on_ground and nac_p is not null")
    pts = con.execute("select distinct round(lat/0.02)::int la, round(lon/0.02)::int lo from t").fetchnumpy()
    cells = [h3.latlng_to_cell(a * 0.02, b * 0.02, res) for a, b in zip(pts["la"], pts["lo"])]
    con.register("cells", pa.table({"la": pts["la"], "lo": pts["lo"], "hex": pa.array(cells, pa.string())}))
    cuts = ", ".join(f"sum((nac_p < {k})::int)::int as b{k}" for k in NACP_CUTS)
    out = (out_dir / "ac_hex_hour.parquet").as_posix()
    con.execute(f"""
        copy (select date_trunc('hour', ts) as hour, c.hex, icao, count(*)::int as n, {cuts},
                     median(alt_geom_ft - alt_baro_ft)::float as geom_minus_baro_ft, mode(adsb_version) as adsb_version
              from t join cells c on round(t.lat/0.02)::int = c.la and round(t.lon/0.02)::int = c.lo
              group by 1, 2, 3 order by 1, 2)
        to '{out}' (format parquet, compression zstd)""")
    con.execute(f"""
        copy (select hour, hex, count(*)::int as n_aircraft,
                     sum((b{DEGRADED_NACP_BELOW} >= {MIN_BAD_SHARE} * n)::int)::int as n_bad, sum(n)::int as n_reports
              from read_parquet('{out}') group by 1, 2 order by 1, 2)
        to '{(out_dir / "hex_hour.parquet").as_posix()}' (format parquet, compression zstd)""")
    return con.execute(f"select count(*) from read_parquet('{out}')").fetchone()[0]


def process_parts(day: date, parts: list, out_dir: Path, workers: int | None = None) -> int:
    """Stream the tar parts of one day into the four per-day tables."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_points = out_dir / "points.tmp.parquet"
    t_min = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()
    names = ("points", "transitions", "jumps")
    paths = (tmp_points, out_dir / "transitions.parquet", out_dir / "jumps.parquet")
    schemas = (POINTS, TRANSITIONS, JUMPS)
    writers = [pq.ParquetWriter(p, s, compression="zstd") for p, s in zip(paths, schemas)]
    counts = dict.fromkeys(names, 0)
    try:
        with tarfile.open(fileobj=ChainReader(parts), mode="r|") as tar, Pool(workers) as pool:
            jobs = ((b, t_min, t_min + 86400) for b in _batches(tar))
            for result in pool.imap(_work, jobs, chunksize=1):
                for name, rows, w, s in zip(names, result, writers, schemas):
                    if rows:
                        w.write_table(_table(rows, s))
                        counts[name] += len(rows)
    finally:
        for w in writers:
            w.close()
    if not counts["points"]:
        raise ValueError("no trace data found in archive")
    n = aggregate(tmp_points, out_dir)
    tmp_points.unlink()
    return n


def backfill_day(day: date, raw_dir: Path = RAW_DIR, days_dir: Path = DAYS_DIR, log: Path = LOG,
                 download=download_day, workers: int | None = None) -> str:
    """Download, process and delete one day. Returns the status written to the log."""
    start = time.time()
    row = {"date": day.isoformat()}
    out_dir = days_dir / day.isoformat()
    try:
        try:
            folder = download(day, raw_dir)
        except requests.HTTPError as e:
            if e.response is None or e.response.status_code != 404:
                raise
            folder = download(day, raw_dir, instance="staging")  # adsb.lol's suggested fallback
            row["note"] = "staging instance"
        parts = sorted(folder.glob("*.tar*"))
        row["raw_mb"] = round(sum(p.stat().st_size for p in parts) / 1e6)
        row["rows"] = process_parts(day, parts, out_dir, workers)
        row["output_mb"] = round(sum(p.stat().st_size for p in out_dir.glob("*.parquet")) / 1e6, 1)
        row["status"] = "ok"
    except requests.HTTPError as e:
        missing = e.response is not None and e.response.status_code == 404
        row["status"] = "missing" if missing else "partial"
        row["note"] = f"HTTP {getattr(e.response, 'status_code', '?')}"
    except Exception as e:  # keep the long job alive; the log says what happened
        row["status"], row["note"] = "partial", f"{type(e).__name__}: {e}"[:200]
    finally:
        clean_raw(raw_dir)
    if row["status"] != "ok" and out_dir.exists():
        shutil.rmtree(out_dir)
    row["seconds"] = round(time.time() - start)
    row["finished_at"] = datetime.now().isoformat(timespec="seconds")
    append_log(row, log)
    return row["status"]


def run(days: list, *, max_days=None, retry_missing=False, min_free_gb=MIN_FREE_GB, raw_dir: Path = RAW_DIR,
        days_dir: Path = DAYS_DIR, log: Path = LOG, download=download_day, workers=None) -> list:
    """Process the listed days in order. Returns [(day, status)] for the days attempted."""
    done = read_log(log)
    clean_raw(raw_dir)
    results = []
    for day in days:
        if max_days is not None and len(results) >= max_days:
            break
        if is_done(day, done, days_dir, retry_missing):
            continue
        free = free_gb(days_dir)
        if free < min_free_gb:
            print(f"stopping: only {free:.1f} GB free, need {min_free_gb} GB", flush=True)
            append_log({"date": day.isoformat(), "status": "low_disk", "note": f"{free:.1f} GB free",
                        "finished_at": datetime.now().isoformat(timespec="seconds")}, log)
            results.append((day, "low_disk"))
            break
        print(f"{datetime.now():%H:%M} {day} starting ({free:.0f} GB free)", flush=True)
        status = backfill_day(day, raw_dir, days_dir, log, download, workers)
        print(f"{datetime.now():%H:%M} {day} {status}", flush=True)
        results.append((day, status))
    return results


def fold_existing(processed: Path = PROCESSED_DIR, days_dir: Path = DAYS_DIR, log: Path = LOG) -> list:
    """Build the per-day hex tables from already-parsed one-minute tables (adsb_<date>.parquet).

    Those runs did not keep transitions or jumps, so the day is logged "from_points", not "ok": a later
    backfill of the same date downloads it again and replaces it with the full set of tables."""
    done = []
    for f in sorted(processed.glob("adsb_*.parquet")):
        day = date.fromisoformat(f.stem.removeprefix("adsb_"))
        out_dir = days_dir / day.isoformat()
        if (out_dir / "ac_hex_hour.parquet").exists():
            continue
        start = time.time()
        out_dir.mkdir(parents=True, exist_ok=True)
        rows = aggregate(f, out_dir)
        append_log({"date": day.isoformat(), "status": "from_points", "rows": rows, "seconds": round(time.time() - start),
                    "output_mb": round(sum(p.stat().st_size for p in out_dir.glob("*.parquet")) / 1e6, 1),
                    "finished_at": datetime.now().isoformat(timespec="seconds"),
                    "note": "no transitions or jumps"}, log)
        print(day, "folded in", flush=True)
        done.append(day)
    return done

"""Parse one day of adsb.lol readsb traces into a clean Parquet table.

Input layout (inside the tar):  traces/<xx>/trace_full_<icao>.json   (gzip-compressed JSON)
Each file is one aircraft for the UTC day:

    {"icao": "89907c", "timestamp": <day start, epoch s>,
     "trace": [[secs_since_timestamp, lat, lon, alt_baro, gs, track, flags, vrate,
                details_or_null, source, alt_geom, geom_rate, ...], ...]}

``details`` is only present on some points. It holds the integrity fields we need:
``nic`` (Navigation Integrity Category), ``nac_p`` (Navigation Accuracy Category for
Position), ``nic_baro``, ``sil`` and the ADS-B ``version``. An aircraft keeps broadcasting the
last values between updates, so we carry them forward until the next ``details`` object.

To keep the table small we keep at most ONE point per aircraft per ``step_s`` seconds
(default 60). Jamming affects many aircraft for hours, so 1-minute sampling loses nothing
that matters for hex-level statistics.

Usage:  python -m gnssjam.parse 2025-06-15
"""

import gzip
import json
import sys
import tarfile
from datetime import date, datetime, timezone
from multiprocessing import Pool
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam.config import PROCESSED_DIR, RAW_DIR

SCHEMA = pa.schema(
    [
        ("ts", pa.timestamp("s", tz="UTC")),
        ("icao", pa.string()),            # 24-bit aircraft address (hex)
        ("lat", pa.float32()),
        ("lon", pa.float32()),
        ("alt_baro_ft", pa.int32()),       # null when on the ground
        ("alt_geom_ft", pa.int32()),
        ("gs_kt", pa.float32()),           # ground speed
        ("on_ground", pa.bool_()),
        ("nic", pa.int8()),
        ("nac_p", pa.int8()),
        ("nic_baro", pa.int8()),
        ("sil", pa.int8()),
        ("adsb_version", pa.int8()),
        ("source", pa.string()),           # adsb_icao, mlat, tisb, ...
    ]
)
COLS = [f.name for f in SCHEMA]


class ChainReader:
    """File-like object that reads several files back to back (the .aa, .ab ... parts)."""

    def __init__(self, paths):
        self.paths = list(paths)
        self.cur = None

    def read(self, n=-1):
        out = b""
        while n < 0 or len(out) < n:
            if self.cur is None:
                if not self.paths:
                    break
                self.cur = open(self.paths.pop(0), "rb")
            chunk = self.cur.read(-1 if n < 0 else n - len(out))
            if not chunk:
                self.cur.close()
                self.cur = None
                continue
            out += chunk
        return out


def _num(x):
    return x if isinstance(x, (int, float)) else None


def _code(x):
    """NIC / NACp / SIL are small integer codes; anything outside 0-11 is a decoding glitch."""
    return x if isinstance(x, int) and 0 <= x <= 11 else None


def parse_trace(raw: bytes, step_s: int = 60, t_min: float = 0, t_max: float = float("inf")):
    """Turn one aircraft file into a list of row tuples (see COLS).

    Only points with t_min <= timestamp < t_max are kept: trace files can start before
    the UTC day they are filed under, and we want exactly one day per Parquet file.
    """
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    d = json.loads(raw)
    icao, t0 = d["icao"], d["timestamp"]
    rows, last_bucket = [], None
    nic = nac_p = nic_baro = sil = ver = None  # carried-forward integrity state
    for p in d["trace"]:
        det = p[8]
        if isinstance(det, dict):  # new details: replace (missing key = unknown)
            nic, nac_p = _code(det.get("nic")), _code(det.get("nac_p"))
            nic_baro, sil, ver = _code(det.get("nic_baro")), _code(det.get("sil")), det.get("version")
        ts = int(t0 + p[0])
        bucket = ts // step_s
        if bucket == last_bucket or p[1] is None or not (t_min <= ts < t_max):
            continue
        last_bucket = bucket
        alt = p[3]
        ground = alt == "ground"
        alt_geom = p[10] if len(p) > 10 else None
        rows.append((ts, icao, p[1], p[2], None if ground else _num(alt), _num(alt_geom),
                     _num(p[4]), ground, nic, nac_p, nic_baro, sil, ver,
                     p[9] if len(p) > 9 else None))
    return rows


def _work(args):
    batch, t_min, t_max = args
    out = []
    for raw in batch:
        out.extend(parse_trace(raw, t_min=t_min, t_max=t_max))
    return out


def _batches(tar, size=200):
    batch = []
    for m in tar:
        if m.isfile() and "/trace_full_" in m.name:
            batch.append(tar.extractfile(m).read())
            if len(batch) >= size:
                yield batch
                batch = []
    if batch:
        yield batch


def parse_day(day: date, raw_dir: Path = RAW_DIR, out_dir: Path = PROCESSED_DIR) -> Path:
    parts = sorted((raw_dir / day.strftime("%Y.%m.%d")).glob("*.tar.*"))
    if not parts:
        raise FileNotFoundError(f"no tar parts for {day}; run gnssjam.download first")
    out = out_dir / f"adsb_{day:%Y-%m-%d}.parquet"
    out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    t_min = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()
    t_max = t_min + 86400
    with tarfile.open(fileobj=ChainReader(parts), mode="r|") as tar, \
            pq.ParquetWriter(out, SCHEMA, compression="zstd") as w, Pool() as pool:
        for rows in pool.imap(_work, ((b, t_min, t_max) for b in _batches(tar)), chunksize=1):
            if rows:
                cols = list(zip(*rows))
                w.write_table(pa.table(dict(zip(COLS, cols)), schema=SCHEMA))
                n += len(rows)
                if n % 1_000_000 < len(rows):
                    print(f"{n:,} rows", flush=True)
    print(f"wrote {n:,} rows to {out}")
    return out


if __name__ == "__main__":
    parse_day(date.fromisoformat(sys.argv[1]))

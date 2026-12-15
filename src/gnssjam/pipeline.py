"""Build the per-day hex tables (noise-filtered) for every parsed day found in data/processed.

Usage:  python -m gnssjam.pipeline            (skips days that are already done)
"""

from datetime import date

import pyarrow.parquet as pq

from gnssjam import hexbin, noise
from gnssjam.config import PROCESSED_DIR


def parsed_days():
    return sorted(date.fromisoformat(p.stem.removeprefix("adsb_")) for p in PROCESSED_DIR.glob("adsb_*.parquet"))


def build_day(d: date, force=False):
    hex_out = PROCESSED_DIR / f"hex_day_clean_{d:%Y-%m-%d}.parquet"
    if hex_out.exists() and not force:
        return
    src = (PROCESSED_DIR / f"adsb_{d:%Y-%m-%d}.parquet").as_posix()
    ac_out = PROCESSED_DIR / f"aircraft_{d:%Y-%m-%d}.parquet"
    if not ac_out.exists():
        pq.write_table(noise.aircraft_stats(src), ac_out)
    pq.write_table(hexbin.day_table(d, clean=True), hex_out)
    print("built", d, flush=True)


if __name__ == "__main__":
    for d in parsed_days():
        try:
            build_day(d)
        except Exception as e:  # a day still being parsed in the background has no valid footer yet
            print("skipped", d, type(e).__name__)

"""Command line for the backfill. See gnssjam/backfill.py for what it does.

    python scripts/backfill.py                          # work through scripts/backfill_days.txt
    python scripts/backfill.py --max-days 2             # only the next two unprocessed days
    python scripts/backfill.py --dates 2025-11-05 2025-11-06
"""

import argparse
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gnssjam import backfill  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days-file", default=str(ROOT / "scripts" / "backfill_days.txt"))
    ap.add_argument("--dates", nargs="+", type=date.fromisoformat, help="process these days instead of the file")
    ap.add_argument("--max-days", type=int)
    ap.add_argument("--retry-missing", action="store_true", help="try days previously logged as missing again")
    ap.add_argument("--min-free-gb", type=float, default=backfill.MIN_FREE_GB)
    ap.add_argument("--workers", type=int, help="parser processes (default: all cores)")
    ap.add_argument("--fold-existing", action="store_true",
                    help="only build per-day tables from already parsed data/processed/adsb_*.parquet")
    a = ap.parse_args()
    if a.fold_existing:
        print("folded", len(backfill.fold_existing()), "day(s)")
        return
    days = a.dates or backfill.read_day_list(a.days_file)
    results = backfill.run(days, max_days=a.max_days, retry_missing=a.retry_missing,
                           min_free_gb=a.min_free_gb, workers=a.workers)
    print(f"attempted {len(results)} day(s):", ", ".join(f"{d} {s}" for d, s in results) or "nothing left to do")


if __name__ == "__main__":
    main()

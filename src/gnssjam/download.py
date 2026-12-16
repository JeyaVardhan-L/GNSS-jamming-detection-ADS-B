"""Download one day of the adsb.lol open ADS-B archive (ODbL 1.0).

adsb.lol publishes one GitHub release per day, e.g. ``v2025.06.15-planes-readsb-prod-0``.
The day's tar archive is split into parts (``.tar.aa``, ``.tar.ab``, ...) because
GitHub limits asset size. We just download all parts; the parser reads them as one stream.

Usage:  python -m gnssjam.download 2025-06-15
"""

import sys
from datetime import date
from pathlib import Path

import requests
from tqdm import tqdm

from gnssjam.config import RAW_DIR

API = "https://api.github.com/repos/adsblol/globe_history_{year}/releases/tags/{tag}"


def day_dir(day: date, raw_dir: Path = RAW_DIR) -> Path:
    return raw_dir / day.strftime("%Y.%m.%d")


def download_day(day: date, raw_dir: Path = RAW_DIR, instance: str = "prod") -> Path:
    """Download all tar parts for ``day``. Skips parts already fully downloaded."""
    tag = f"v{day:%Y.%m.%d}-planes-readsb-{instance}-0"
    info = requests.get(API.format(year=day.year, tag=tag), timeout=60)
    info.raise_for_status()
    out = day_dir(day, raw_dir)
    out.mkdir(parents=True, exist_ok=True)

    for asset in info.json()["assets"]:
        target = out / asset["name"]
        if target.exists() and target.stat().st_size == asset["size"]:
            print(f"already have {target.name}")
            continue
        with requests.get(asset["browser_download_url"], stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(target, "wb") as f, tqdm(
                total=asset["size"], unit="B", unit_scale=True, desc=asset["name"], disable=None
            ) as bar:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
                    bar.update(len(chunk))
    return out


if __name__ == "__main__":
    download_day(date.fromisoformat(sys.argv[1]))

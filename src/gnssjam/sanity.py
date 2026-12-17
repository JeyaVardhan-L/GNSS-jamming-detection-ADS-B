"""Sanity-check plots for a parsed day, and a tiny sample file for the repo.

Usage:  python -m gnssjam.sanity 2025-06-15
Writes docs/img/sanity_<date>.png and data/sample/sample_<date>.parquet
"""

import sys
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from gnssjam import db
from gnssjam.config import DEGRADED_NACP_BELOW, DOCS_DIR, PROCESSED_DIR, SAMPLE_DIR

# Rough boxes around regions with well-known GNSS interference (lon/lat degrees).
SAMPLE_REGIONS = {
    "Baltic": (14, 50, 32, 62),
    "Eastern Mediterranean": (28, 30, 40, 38),
    "Persian Gulf": (47, 23, 58, 31),
}


def make_plots(day: date) -> None:
    f = PROCESSED_DIR / f"adsb_{day:%Y-%m-%d}.parquet"
    con = db.connect()
    con.execute(f"create view t as select * from read_parquet('{f.as_posix()}') where not on_ground")

    fig, ax = plt.subplots(2, 2, figsize=(13, 8))

    # 1. NACp histogram. Healthy GNSS gives mostly 9-11; low values = degraded.
    nacp = con.execute("select nac_p, count(*) from t where nac_p is not null group by 1 order by 1").fetchall()
    ax[0, 0].bar([r[0] for r in nacp], [r[1] for r in nacp], color=["#c0392b" if r[0] < DEGRADED_NACP_BELOW else "#2980b9" for r in nacp])
    ax[0, 0].set_yscale("log")
    ax[0, 0].set(title=f"NACp distribution (red = below {DEGRADED_NACP_BELOW}, 'degraded')", xlabel="NACp", ylabel="reports (log)")

    # 2. NIC histogram.
    nic = con.execute("select nic, count(*) from t where nic is not null group by 1 order by 1").fetchall()
    ax[0, 1].bar([r[0] for r in nic], [r[1] for r in nic], color="#16a085")
    ax[0, 1].set_yscale("log")
    ax[0, 1].set(title="NIC distribution", xlabel="NIC", ylabel="reports (log)")

    # 3. Reports per UTC hour: should be a smooth day/night traffic curve, no gaps.
    hours = con.execute("select hour(ts) h, count(*) n, avg((nac_p < ?)::int) bad from t where nac_p is not null group by 1 order by 1", [DEGRADED_NACP_BELOW]).fetchall()
    ax[1, 0].bar([r[0] for r in hours], [r[1] for r in hours], color="#7f8c8d")
    ax[1, 0].set(title="Reports per UTC hour (check: no gaps)", xlabel="UTC hour", ylabel="reports")
    twin = ax[1, 0].twinx()
    twin.plot([r[0] for r in hours], [100 * r[2] for r in hours], color="#c0392b")
    twin.set_ylabel("% degraded (NACp)", color="#c0392b")

    # 4. Where are the degraded reports? Should be clustered (jamming), not uniform.
    ok = con.execute("select lon, lat from t where nac_p >= ? and random() < 0.01", [DEGRADED_NACP_BELOW]).fetchnumpy()
    bad = con.execute("select lon, lat from t where nac_p < ? and random() < 0.2", [DEGRADED_NACP_BELOW]).fetchnumpy()
    ax[1, 1].scatter(ok["lon"], ok["lat"], s=0.2, c="#bdc3c7", label="NACp ok (1% sample)")
    ax[1, 1].scatter(bad["lon"], bad["lat"], s=0.5, c="#c0392b", label="degraded (20% sample)")
    ax[1, 1].set(title="Coverage and degraded reports", xlabel="lon", ylabel="lat", xlim=(-180, 180), ylim=(-60, 85))
    ax[1, 1].legend(markerscale=15, loc="lower left")

    fig.suptitle(f"ADS-B sanity checks, {day} (airborne reports, 1/min per aircraft)")
    fig.tight_layout()
    out = DOCS_DIR / "img" / f"sanity_{day:%Y-%m-%d}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110)
    print("saved", out)


def make_sample(day: date) -> None:
    """Write a small committed sample: one 6-hour window over three known-jamming regions."""
    f = PROCESSED_DIR / f"adsb_{day:%Y-%m-%d}.parquet"
    cond = " or ".join(f"(lon between {a} and {c} and lat between {b} and {d})" for a, b, c, d in SAMPLE_REGIONS.values())
    out = SAMPLE_DIR / f"sample_{day:%Y-%m-%d}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    db.connect().execute(
        f"copy (select * from read_parquet('{f.as_posix()}') "
        f"where ({cond}) and hour(ts) between 6 and 11 and not on_ground "
        f"order by ts) to '{out.as_posix()}' (format parquet, compression zstd)"
    )
    print("saved", out, f"{out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1])
    make_plots(d)
    make_sample(d)

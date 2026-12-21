"""Draw the README header banner (docs/img/banner.png) from the demo data.

Every hexagon in the picture is real: clean and degraded H3 cells for one day of
the processed window, the suspected-spoofing cells and the interference-source
estimates, all read from data/demo/. Run from the repository root:

    python tools/readme/make_banner.py            # default day 2025-06-18
    python tools/readme/make_banner.py 2025-06-15
"""

from __future__ import annotations

import sys
from pathlib import Path

import h3
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "data" / "demo"
OUT = ROOT / "docs" / "img" / "banner.png"

# Map window, centred on Europe, the Middle East and India. The map sits on the right of
# the banner; matplotlib widens the longitude range to keep a 45-degree aspect.
LON0, LON1, LAT0, LAT1 = -14.0, 96.0, 17.0, 69.0
MAP_AXES = [0.36, 0.0, 0.64, 1.0]
W, H, DPI = 16.0, 4.6, 160  # 2560 x 736 px

BG = "#070b14"
CLEAN = "#2a9d8f"
TOO_FEW = "#1a2533"
YELLOW = "#f2c14e"
RED = "#ef4444"
VIOLET = "#a78bfa"
TEXT = "#e8edf5"
MUTED = "#8b97ab"


def _font(names: list[str]) -> str | None:
    for name in names:
        try:
            family, _, weight = name.partition(":")
            props = font_manager.FontProperties(family=family, weight=weight or "normal")
            return font_manager.findfont(props, fallback_to_default=False)
        except ValueError:
            continue
    return None


def _polys(cells: pd.Series) -> list[np.ndarray]:
    out = []
    for c in cells:
        ring = np.array([(lon, lat) for lat, lon in h3.cell_to_boundary(c)])
        if np.ptp(ring[:, 0]) > 180:  # skip antimeridian cells
            continue
        out.append(ring)
    return out


def main(day: str = "2025-06-18") -> None:
    d = pd.Timestamp(day).date()
    cov = pd.read_parquet(DEMO / "coverage.parquet")
    hexes = pd.read_parquet(DEMO / "hexes.parquet")
    spoof = pd.read_parquet(DEMO / "spoofing.parquet")
    jam = pd.read_parquet(DEMO / "jammers.parquet")

    cov = cov[pd.to_datetime(cov.day).dt.date == d]
    hexes = hexes[pd.to_datetime(hexes.day).dt.date == d]
    spoof_cells = spoof.hex.unique()  # all suspected cells in the window, drawn as outlines

    fig = plt.figure(figsize=(W, H), dpi=DPI, facecolor=BG)
    ax = fig.add_axes(MAP_AXES, facecolor=BG)
    ax.set_xlim(LON0, LON1)
    ax.set_ylim(LAT0, LAT1)
    ax.set_aspect(1 / np.cos(np.radians(45)), adjustable="datalim")
    ax.axis("off")

    layers = [
        (cov[cov.state == "too_few"].hex, TOO_FEW, 0.9),
        (cov[cov.state == "clean"].hex, CLEAN, 0.5),
        (hexes[hexes.cls == "yellow"].hex, YELLOW, 0.9),
        (hexes[hexes.cls == "red"].hex, RED, 0.95),
    ]
    for cells, color, alpha in layers:
        ax.add_collection(PolyCollection(_polys(cells), facecolors=color, edgecolors=BG, linewidths=0.35, alpha=alpha))
    ax.add_collection(PolyCollection(_polys(pd.Series(spoof_cells)), facecolors="none", edgecolors=VIOLET, linewidths=0.9))

    # Soft glow under the red cells.
    red = hexes[hexes.cls == "red"]
    ax.scatter(red.lon, red.lat, s=260, color=RED, alpha=0.06, linewidths=0, zorder=1)

    for _, j in jam.iterrows():
        if LON0 < j.lon < LON1 and LAT0 < j.lat < LAT1:
            r = j.radius_km / 111.0
            t = np.linspace(0, 2 * np.pi, 80)
            ax.plot(j.lon + r * np.cos(t) / np.cos(np.radians(j.lat)), j.lat + r * np.sin(t),
                    color="#60a5fa", lw=1.1, alpha=0.9)
            ax.scatter([j.lon], [j.lat], s=7, color="#60a5fa", zorder=5)

    # Fade the left edge of the map into the background so the title reads cleanly.
    fade = fig.add_axes([MAP_AXES[0] - 0.01, 0, 0.16, 1], zorder=6)
    fade.axis("off")
    rgba = np.zeros((1, 256, 4))
    rgba[..., :3] = matplotlib.colors.to_rgb(BG)
    rgba[0, :, 3] = np.linspace(1.0, 0.0, 256) ** 1.3
    fade.imshow(rgba, aspect="auto", interpolation="bicubic")
    ax.set_zorder(2)

    bold = _font(["Inter Display:bold", "Inter:bold", "DejaVu Sans:bold"])
    regular = _font(["Inter", "DejaVu Sans"])
    fb = font_manager.FontProperties(fname=bold) if bold else None
    fr = font_manager.FontProperties(fname=regular) if regular else None

    fig.text(0.045, 0.70, "GNSS JAMMING", color=TEXT, fontproperties=fb, fontsize=50, zorder=10)
    fig.text(0.045, 0.555, "detection from ADS-B", color=TEXT, fontproperties=fr, fontsize=30, alpha=0.92, zorder=10)
    fig.text(0.046, 0.355, "Mapping satellite-navigation interference from\nwhat aircraft report about their own position",
             color=MUTED, fontproperties=fr, fontsize=14, linespacing=1.5, zorder=10)

    x = 0.046
    for label, color in [("clean", CLEAN), ("degraded", YELLOW), ("severe", RED), ("suspected spoofing", VIOLET),
                         ("source estimate", "#60a5fa")]:
        fig.patches.append(plt.Rectangle((x, 0.215), 0.009, 0.03, transform=fig.transFigure, color=color, zorder=10))
        t = fig.text(x + 0.014, 0.216, label, color=MUTED, fontproperties=fr, fontsize=11, zorder=10)
        fig.canvas.draw()
        x += t.get_window_extent().width / fig.bbox.width + 0.024

    fig.text(0.046, 0.09, f"H3 hexagons · real data · adsb.lol (ODbL) · {day}", color=MUTED, alpha=0.7,
             fontproperties=fr, fontsize=10.5, zorder=10)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=DPI, facecolor=BG)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main(*sys.argv[1:2])

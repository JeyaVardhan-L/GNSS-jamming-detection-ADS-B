"""Render an animated GIF of the hotspot map, one frame per day (for the README).

Uses data/demo (hotspots, events, jammer estimates) and, for geographic context, the faint outline of every
hex that had aircraft (from data/processed, so this script runs offline on the full pipeline output).

Usage:  python -m gnssjam.make_gif
"""

import io
import json

import h3
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pyarrow.parquet as pq
from matplotlib.collections import PolyCollection
from matplotlib.patches import Ellipse
from PIL import Image

from gnssjam.config import DATA_DIR, DOCS_DIR, PROCESSED_DIR
from gnssjam.render import COLORS, hatch_background, legend

BBOX = (-12, 18, 75, 68)  # lon_min, lat_min, lon_max, lat_max: Europe, Middle East, Caucasus
PLACES = {"Kaliningrad": (20.5, 54.7), "Helsinki": (24.9, 60.2), "Istanbul": (29.0, 41.0),
          "Tel Aviv": (34.8, 32.1), "Dubai": (55.3, 25.2), "Tehran": (51.4, 35.7), "Moscow": (37.6, 55.8)}


def _ring(h):
    r = [(lon, lat) for lat, lon in h3.cell_to_boundary(h)]
    return r if max(x for x, _ in r) - min(x for x, _ in r) < 180 else None


def main():
    demo = DATA_DIR / "demo"
    hexes = pq.read_table(demo / "hexes.parquet").to_pydict()
    events = pq.read_table(demo / "events.parquet").to_pydict()
    jam = pq.read_table(demo / "jammers.parquet").to_pydict()
    days = sorted(set(hexes["day"]))

    frames = []
    for d in days:
        fig, ax = plt.subplots(figsize=(10, 6.2), dpi=90, facecolor="#10151c")
        hatch_background(ax)  # anything not covered by a hexagon below is "no coverage"
        hx = pq.read_table(PROCESSED_DIR / f"hex_day_clean_{d:%Y-%m-%d}.parquet").to_pydict()
        for cls in ("unknown", "green"):  # measured but not degraded: light grey or green
            ring = [p for h, c, lo, la in zip(hx["hex"], hx["cls"], hx["lon"], hx["lat"])
                    if c == cls and BBOX[0] <= lo <= BBOX[2] and BBOX[1] <= la <= BBOX[3] and (p := _ring(h))]
            ax.add_collection(PolyCollection(ring, facecolors=COLORS[cls], edgecolors="none", zorder=1))
        idx = [i for i, x in enumerate(hexes["day"]) if x == d and BBOX[0] <= hexes["lon"][i] <= BBOX[2]
               and BBOX[1] <= hexes["lat"][i] <= BBOX[3]]
        ev_hex = {h for i in range(len(events["id"])) if events["start"][i] <= d <= events["end"][i]
                  for h in json.loads(events["hexes"][i])}
        polys, fc, ec, lw = [], [], [], []
        for i in sorted(idx, key=lambda i: hexes["cls"][i] == "red"):
            p = _ring(hexes["hex"][i])
            if p:
                polys.append(p)
                fc.append(COLORS[hexes["cls"][i]])
                is_ev = hexes["hex"][i] in ev_hex
                ec.append("white" if is_ev else "none")
                lw.append(1.2 if is_ev else 0)
        ax.add_collection(PolyCollection(polys, facecolors=fc, edgecolors=ec, linewidths=lw, zorder=2))
        for i in range(len(jam["label"])):
            if jam["source"][i] == "hotspot" or jam["day"][i] == d:
                la, lo, r = jam["lat"][i], jam["lon"][i], jam["radius_km"][i]
                ax.add_patch(Ellipse((lo, la), 2 * r / (111.2 * np.cos(np.radians(la))), 2 * r / 111.2,
                                     fill=True, fc=(0.2, 0.6, 0.86, 0.25), ec="#3498db", lw=1.5))
        for name, (lo, la) in PLACES.items():
            ax.text(lo, la, name, color="#9aa7b4", fontsize=7, ha="center")
        ax.set_xlim(BBOX[0], BBOX[2])
        ax.set_ylim(BBOX[1], BBOX[3])
        ax.set_aspect(1 / 0.65)
        ax.axis("off")
        ax.text(0.01, 0.98, f"{d:%d %b %Y}", transform=ax.transAxes, color="white", fontsize=18, va="top", weight="bold")
        ax.text(0.01, 0.90, "GNSS-band interference seen through ADS-B", transform=ax.transAxes, color="#cfd8e0", fontsize=9, va="top")
        ax.text(0.01, 0.02, "white outline = new event | blue = jammer estimate (95%)",
                transform=ax.transAxes, color="#cfd8e0", fontsize=7, zorder=5)
        legend(ax, loc="lower right")
        fig.tight_layout(pad=0.2)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
        plt.close(fig)
        frames.append(Image.open(buf).convert("RGB").quantize(colors=64))
    out = DOCS_DIR / "img" / "hotspots.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=900, loop=0, optimize=True)
    print("saved", out, f"{out.stat().st_size / 1e6:.2f} MB", len(frames), "frames")


if __name__ == "__main__":
    main()

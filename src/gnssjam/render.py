"""Render the baseline hex map (static PNGs for docs/ and an interactive Folium HTML).

Usage:  python -m gnssjam.render 2025-06-15
"""

import sys
from datetime import date

import h3
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pyarrow.parquet as pq
from matplotlib.collections import PolyCollection
from matplotlib.patches import Patch, Rectangle

from gnssjam import coverage
from gnssjam.config import DOCS_DIR, PROCESSED_DIR

COLORS = {"green": coverage.COLOURS["clean"], "yellow": coverage.COLOURS["degraded"],
          "red": coverage.COLOURS["degraded_high"], "unknown": coverage.COLOURS["too_few"]}


def hatch_background(ax):
    """Hatch the whole plot: anywhere no hexagon is drawn is "no coverage", never "clean"."""
    ax.add_patch(Rectangle((-180, -90), 360, 180, facecolor="#161b22", edgecolor=coverage.COLOURS["no_coverage"],
                           hatch="////", linewidth=0, zorder=0))


def legend(ax, **kw):
    handles = [Patch(facecolor="#161b22", edgecolor="#7a828c", hatch="////", label="no coverage"),
               Patch(color=COLORS["unknown"], label="too few aircraft"),
               Patch(color=COLORS["green"], label="clean (<=2% degraded)"),
               Patch(color=COLORS["yellow"], label="2-10% degraded"),
               Patch(color=COLORS["red"], label=">10% degraded")]
    ax.legend(handles=handles, fontsize=7, labelcolor="white", facecolor="#10151c", edgecolor="#333", **kw)

# Regions with well-documented GNSS interference, plus quiet control regions.
# (lon_min, lat_min, lon_max, lat_max)
REGIONS = {
    "Baltic / Kaliningrad / Gulf of Finland": (13, 52, 33, 62),
    "Eastern Mediterranean / Levant": (29, 29, 40, 38),
    "Persian Gulf / Iraq / Iran": (44, 22, 60, 34),
    "Black Sea": (27, 40, 42, 47),
}
CONTROLS = {
    "Control: contiguous US": (-125, 25, -67, 49),
    "Control: Iberia + France": (-9, 36, 8, 50),
}


def _polys(hexes):
    # h3 returns (lat, lon); matplotlib wants (lon, lat).
    # Hexes that straddle the antimeridian (lon jumps from +180 to -180) would be drawn as a
    # stripe across the whole map, so we skip them in the static plot.
    out = []
    for h in hexes:
        ring = [(lon, lat) for lat, lon in h3.cell_to_boundary(h)]
        lons = [x for x, _ in ring]
        out.append(ring if max(lons) - min(lons) < 180 else [])
    return out


def draw(ax, tbl, bbox=None, show_unknown=True):
    cols = tbl.to_pydict()
    idx = [i for i, c in enumerate(cols["cls"]) if show_unknown or c != "unknown"]
    # draw order: unknown, green, yellow, red so the interesting ones sit on top
    order = {"unknown": 0, "green": 1, "yellow": 2, "red": 3}
    idx.sort(key=lambda i: order[cols["cls"][i]])
    if bbox:
        x0, y0, x1, y1 = bbox
        idx = [i for i in idx if x0 <= cols["lon"][i] <= x1 and y0 <= cols["lat"][i] <= y1]
    polys = _polys([cols["hex"][i] for i in idx])
    keep = [k for k, poly in enumerate(polys) if poly]
    idx, polys = [idx[k] for k in keep], [polys[k] for k in keep]
    pc = PolyCollection(
        polys,
        facecolors=[COLORS[cols["cls"][i]] for i in idx],
        edgecolors="none", linewidths=0, zorder=2,
    )
    ax.add_collection(pc)
    hatch_background(ax)
    ax.set_aspect(1 / 0.7)  # crude: compensate longitude shrink at mid-latitudes
    if bbox:
        ax.set_xlim(bbox[0], bbox[2])
        ax.set_ylim(bbox[1], bbox[3])
    else:
        ax.set_xlim(-180, 180)
        ax.set_ylim(-58, 80)


def save_pngs(day, tbl):
    out = DOCS_DIR / "img"
    out.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 6.5), facecolor="#10151c")
    draw(ax, tbl)
    ax.set_title(f"GNSS-band interference baseline, {day}: % of aircraft with degraded NACp per H3 hex "
                 "(hatched = no coverage)", color="white", fontsize=9)
    legend(ax, loc="lower left")
    ax.tick_params(colors="#888")
    fig.tight_layout()
    fig.savefig(out / f"baseline_world_{day}.png", dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(13, 10), facecolor="#10151c")
    for ax, (name, bbox) in zip(axes.flat, REGIONS.items()):
        draw(ax, tbl, bbox)
        ax.set_title(name, color="white", fontsize=10)
        ax.tick_params(colors="#888", labelsize=7)
    legend(axes.flat[0], loc="upper left")
    fig.suptitle(f"Known jamming regions, {day}", color="white")
    fig.tight_layout()
    fig.savefig(out / f"baseline_regions_{day}.png", dpi=110, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("saved PNGs in", out)


def save_folium(day, tbl):
    """Interactive map. Only coloured hexes with >= 5 aircraft that are yellow/red are drawn
    (green would be tens of thousands of polygons and hide the point)."""
    import folium
    cols = tbl.to_pydict()
    m = folium.Map(location=[45, 30], zoom_start=4, tiles="OpenStreetMap")
    for i, c in enumerate(cols["cls"]):
        if c in ("yellow", "red"):
            ring = [(lat, lon) for lat, lon in h3.cell_to_boundary(cols["hex"][i])]
            folium.Polygon(ring, color=COLORS[c], weight=0.5, fill=True, fill_opacity=0.55,
                           tooltip=f"{cols['pct_bad'][i]:.0f}% of {cols['n_aircraft'][i]} aircraft degraded").add_to(m)
    out = PROCESSED_DIR / f"baseline_map_{day}.html"
    m.save(out)
    print("saved", out)


def validate(tbl):
    """Share of red / yellow hexes (among hexes with enough aircraft) per region."""
    cols = tbl.to_pydict()
    print(f"{'region':42s} {'hexes':>6s} {'red%':>6s} {'yellow%':>8s} {'worst%':>7s}")
    rows = []
    for name, (x0, y0, x1, y1) in {**REGIONS, **CONTROLS}.items():
        sel = [i for i in range(len(cols["hex"]))
               if cols["cls"][i] != "unknown" and x0 <= cols["lon"][i] <= x1 and y0 <= cols["lat"][i] <= y1]
        n = len(sel) or 1
        red = 100 * sum(cols["cls"][i] == "red" for i in sel) / n
        yel = 100 * sum(cols["cls"][i] == "yellow" for i in sel) / n
        worst = max((cols["pct_bad"][i] for i in sel), default=0)
        rows.append((name, len(sel), red, yel, worst))
        print(f"{name:42s} {len(sel):6d} {red:6.1f} {yel:8.1f} {worst:7.1f}")
    return rows


if __name__ == "__main__":
    d = date.fromisoformat(sys.argv[1])
    t = pq.read_table(PROCESSED_DIR / f"hex_day_{d:%Y-%m-%d}.parquet")
    validate(t)
    save_pngs(d, t)
    save_folium(d, t)

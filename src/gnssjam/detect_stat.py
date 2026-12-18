"""Event detection, statistical baseline: a robust z-score of each hex against its own past.

A "new jamming event" means a hex that is much worse today than it normally is. For each hex and
day we look at the previous WINDOW days of the same hex and compute

    z = (pct_bad_today - median_past) / max(1.4826 * MAD_past, SIGMA_FLOOR)

The median and MAD (median absolute deviation) are robust: one old bad day does not inflate the
baseline the way a mean and standard deviation would. SIGMA_FLOOR stops tiny hex-to-hex noise
from exploding z when the past was perfectly flat. A hex-day is flagged when z is large AND
the absolute level is high AND enough aircraft flew through it. Flagged neighbouring hex-days are then
merged into events (connected components over space and consecutive days).

Persistent jamming (e.g. Kaliningrad every day) is NOT flagged: it is the new normal. That is
deliberate: we want new events. The persistent hexes are the "hotspot" layer on the map.

Usage:  python -m gnssjam.detect_stat
"""

from collections import defaultdict
from datetime import date, timedelta

import h3
import numpy as np
import pyarrow.parquet as pq

from gnssjam.config import MIN_AIRCRAFT_PER_HEX, PROCESSED_DIR

WINDOW = 7          # days of history per hex
MIN_HISTORY = 3     # need at least this many valid past days
SIGMA_FLOOR = 3.0   # percentage points
Z_MIN = 4.0
MIN_PCT = 10.0      # absolute level to call it an event (gpsjam red threshold)
MIN_JUMP = 10.0     # and at least this many points above the hex's own median


def load_hex_days(pattern="hex_day_clean_*.parquet"):
    """Return {hex: {day: (pct_bad, n_aircraft)}} plus {hex: (lat, lon)}."""
    series, pos = defaultdict(dict), {}
    for p in sorted(PROCESSED_DIR.glob(pattern)):
        t = pq.read_table(p).to_pydict()
        d = date.fromisoformat(p.stem[-10:])
        for h, pct, n, la, lo in zip(t["hex"], t["pct_bad"], t["n_aircraft"], t["lat"], t["lon"]):
            series[h][d] = (pct, n)
            pos[h] = (la, lo)
    return series, pos


MAX_BASELINE_GAP = 21   # "processed" baseline: ignore history older than this many calendar days


def baseline_values(days, d, window, min_aircraft, mode="calendar", processed=None):
    """Degraded shares used as the baseline for hex-day d.

    calendar:  the previous `window` calendar days that were processed (a gap shortens the baseline).
    processed: the previous `window` processed days within MAX_BASELINE_GAP days, however far apart, for sampled
               blocks where a gap would otherwise leave too little history. Same arithmetic, older data."""
    if mode == "calendar":
        cand = [d - timedelta(k) for k in range(1, window + 1)]
    elif mode == "processed":  # `processed`: every day that was processed for any hexagon
        cand = sorted((x for x in processed if 0 < (d - x).days <= MAX_BASELINE_GAP), reverse=True)[:window]
    else:
        raise ValueError(mode)
    return [days[x][0] for x in cand if x in days and days[x][1] >= min_aircraft]


def flag_hex_days(series, window=WINDOW, z_min=Z_MIN, min_aircraft=MIN_AIRCRAFT_PER_HEX, baseline="calendar"):
    """Return a list of dicts: one per flagged hex-day."""
    out = []
    processed = sorted({d for days in series.values() for d in days})
    for h, days in series.items():
        for d, (pct, n) in days.items():
            if n < min_aircraft or pct < MIN_PCT:
                continue
            past = baseline_values(days, d, window, min_aircraft, baseline, processed)
            if len(past) < MIN_HISTORY:
                continue
            med = float(np.median(past))
            mad = float(np.median(np.abs(np.array(past) - med)))
            z = (pct - med) / max(1.4826 * mad, SIGMA_FLOOR)
            if z >= z_min and pct - med >= MIN_JUMP:
                out.append({"hex": h, "day": d, "pct_bad": pct, "n_aircraft": n, "baseline": med, "z": z})
    return out


def group_events(flags, pos):
    """Merge flagged hex-days that touch in space (adjacent hexes) and time (same or next day)."""
    nodes = {(f["hex"], f["day"]): f for f in flags}
    parent = {k: k for k in nodes}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for (h, d) in nodes:
        for dd in (d, d + timedelta(1)):
            for nb in h3.grid_disk(h, 1):
                if (nb, dd) in nodes and (nb, dd) != (h, d):
                    parent[find((nb, dd))] = find((h, d))
    groups = defaultdict(list)
    for k in nodes:
        groups[find(k)].append(nodes[k])
    events = []
    for g in groups.values():
        w = np.array([f["n_aircraft"] for f in g], float)
        lat = np.average([pos[f["hex"]][0] for f in g], weights=w)
        lon = np.average([pos[f["hex"]][1] for f in g], weights=w)
        events.append({
            "start": min(f["day"] for f in g), "end": max(f["day"] for f in g),
            "n_hexes": len({f["hex"] for f in g}), "n_hex_days": len(g),
            "peak_pct": max(f["pct_bad"] for f in g), "max_z": max(f["z"] for f in g),
            "peak_day": max({f["day"] for f in g}, key=lambda dd: sum(f["day"] == dd for f in g)),
            "aircraft": int(w.sum()), "lat": float(lat), "lon": float(lon),
            "hexes": sorted({f["hex"] for f in g}),
        })
    return sorted(events, key=lambda e: (e["start"], -e["n_hexes"]))


if __name__ == "__main__":
    series, pos = load_hex_days()
    flags = flag_hex_days(series)
    events = group_events(flags, pos)
    print(f"{len(flags)} flagged hex-days -> {len(events)} events")
    big = [e for e in events if e["n_hexes"] >= 3]
    print(f"{len(big)} events with >= 3 hexes:")
    for e in big:
        print(f"  {e['start']}..{e['end']}  hexes={e['n_hexes']:3d}  peak={e['peak_pct']:5.1f}%  "
              f"centre=({e['lat']:.1f}, {e['lon']:.1f})  aircraft={e['aircraft']}")

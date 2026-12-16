"""Build the small pre-processed dataset used by the Streamlit app (data/demo/, committed to git).

Outputs
  hexes.parquet    hotspot hexes per day (yellow/red, >= 5 aircraft): day, hex, lat, lon, n_aircraft, pct_bad, cls
  coverage.parquet measured hexes that are not degraded, per day: day, hex (compacted, mixed res), state
  events.parquet   detected events: id, start, end, n_hexes, peak_pct, lat, lon, aircraft, confirmed_by_ml, hexes (json)
  jammers.parquet  jammer location estimates: label, day, lat, lon, radius_km, k, n_aircraft, source
  meta.json        days covered, thresholds, data licence note

Usage:  python -m gnssjam.build_demo
"""

import json
from datetime import date
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import config, coverage, detect_ml, detect_stat, locate

DEMO = config.DATA_DIR / "demo"
MIN_EVENT_HEXES = 3
MAX_EVENT_FITS = 8
# Well-known interference regions, localised on one day as a "hotspot" layer (labels are ours).
REGIONS = {
    "Kaliningrad / S. Baltic": (53, 57, 17, 25),
    "Gulf of Finland": (59, 61, 23, 31),
    "Black Sea (Turkish coast)": (40.5, 43.5, 33, 41),
    "Eastern Mediterranean": (31, 36, 33, 37),
    "Persian Gulf": (23, 27, 50, 57),
}
REGION_DAY = date(2025, 6, 15)


def _fit_job(job):
    label, day, bbox, source = job
    try:
        rep = locate.load_reports(day, bbox)
        if rep["bad"].sum() < 50:
            return None
        e = locate.fit(rep, bbox)
    except Exception as ex:  # keep the build going; report which one failed
        print("fit failed", label, type(ex).__name__, ex)
        return None
    return {"label": label, "day": day, "lat": e["lat"], "lon": e["lon"], "radius_km": e["radius_km"],
            "k": e["k"], "n_aircraft": e["n_aircraft"], "source": source}


def main():
    DEMO.mkdir(parents=True, exist_ok=True)
    series, pos = detect_stat.load_hex_days()
    days = sorted({d for v in series.values() for d in v})

    # 1. hotspot hexes
    rows = [(d, h, pos[h][0], pos[h][1], n, pct, "red" if pct > config.RED_PCT else "yellow")
            for h, v in series.items() for d, (pct, n) in v.items()
            if n >= config.MIN_AIRCRAFT_PER_HEX and pct > config.YELLOW_PCT]
    rows.sort()
    cols = list(zip(*rows))
    pq.write_table(pa.table({"day": cols[0], "hex": cols[1], "lat": pa.array(cols[2], pa.float32()),
                             "lon": pa.array(cols[3], pa.float32()), "n_aircraft": pa.array(cols[4], pa.int16()),
                             "pct_bad": pa.array(cols[5], pa.float32()), "cls": cols[6]}),
                   DEMO / "hexes.parquet", compression="zstd")

    # 1b. where we measured something that was not degraded (clean or too few aircraft)
    cov = {"day": [], "hex": [], "state": []}
    for d in days:
        by_state = {"clean": [], "too_few": []}
        for h, v in series.items():
            if d in v:
                st = coverage.state(v[d][1], v[d][0])
                if st in by_state:
                    by_state[st].append(h)
        for st, cells in by_state.items():
            for c in coverage.compact(cells):
                cov["day"].append(d)
                cov["hex"].append(c)
                cov["state"].append(st)
    pq.write_table(pa.table(cov), DEMO / "coverage.parquet", compression="zstd")

    # 2. events (statistical detector), marked if the ML detector also flagged one of their hex-days
    flags = detect_stat.flag_hex_days(series)
    events = [e for e in detect_stat.group_events(flags, pos) if e["n_hexes"] >= MIN_EVENT_HEXES]
    ml = detect_ml.MLDetector(rate=0.02).fit(series)
    ml_flags = set(ml.flag(series, [(h, d) for h, v in series.items() for d in v]))
    flagged_days = {(f["hex"], f["day"]) for f in flags}
    for i, e in enumerate(events, 1):
        e["id"] = i
        hex_days = [(h, d) for h, d in flagged_days if h in set(e["hexes"]) and e["start"] <= d <= e["end"]]
        e["confirmed_by_ml"] = any(hd in ml_flags for hd in hex_days)

    # 3. jammer estimates: top events by aircraft count + the fixed regions
    jobs = []
    for e in sorted(events, key=lambda e: -e["aircraft"])[:MAX_EVENT_FITS]:
        lats = [pos[h][0] for h in e["hexes"]]
        lons = [pos[h][1] for h in e["hexes"]]
        bbox = (max(min(lats) - 1.5, -85), min(max(lats) + 1.5, 85), min(lons) - 2.0, max(lons) + 2.0)
        jobs.append((f"Event {e['id']}", e["peak_day"], bbox, "event"))
    jobs += [(name, REGION_DAY, bbox, "hotspot") for name, bbox in REGIONS.items()]
    with Pool(4) as pool:
        fits = [f for f in pool.map(_fit_job, jobs) if f]

    ev_cols = {
        "id": [e["id"] for e in events], "start": [e["start"] for e in events], "end": [e["end"] for e in events],
        "peak_day": [e["peak_day"] for e in events], "n_hexes": [e["n_hexes"] for e in events],
        "peak_pct": [round(e["peak_pct"], 1) for e in events], "lat": [e["lat"] for e in events],
        "lon": [e["lon"] for e in events], "aircraft": [e["aircraft"] for e in events],
        "confirmed_by_ml": [e["confirmed_by_ml"] for e in events],
        "hexes": [json.dumps(e["hexes"]) for e in events],
    }
    pq.write_table(pa.table(ev_cols), DEMO / "events.parquet", compression="zstd")
    jcols = {k: [f[k] for f in fits] for k in ["label", "day", "lat", "lon", "radius_km", "k", "n_aircraft", "source"]}
    pq.write_table(pa.table(jcols), DEMO / "jammers.parquet", compression="zstd")

    meta = {"days": [days[0].isoformat(), days[-1].isoformat()], "n_days": len(days),
            "h3_resolution": config.H3_RESOLUTION, "degraded_nacp_below": config.DEGRADED_NACP_BELOW,
            "source": "adsb.lol globe_history (ODbL 1.0), 2025-06-12..2025-06-22, faulty transponders removed",
            "n_events": len(events), "n_jammer_estimates": len(fits)}
    (DEMO / "meta.json").write_text(json.dumps(meta, indent=2))
    print(meta)
    for p in sorted(DEMO.iterdir()):
        print(f"{p.name:18s} {p.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()

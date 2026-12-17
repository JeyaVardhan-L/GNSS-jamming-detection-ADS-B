"""Run old and new localisation on real backfilled days (transition tables exist for 2025-06-12 and 2025-11-05).

Usage: python scripts/localise_real.py 2025-06-12 52 60 12 32
Prints estimates only. There is no ground truth, so these are estimates from geometry, not confirmed sites."""

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gnssjam import locate  # noqa: E402
from gnssjam import locate_nls as L

day = date.fromisoformat(sys.argv[1])
bbox = tuple(float(x) for x in sys.argv[2:6])
t = L.load_transitions(day, bbox)
n_raw = len(t["lat"])
keep = L.drop_blips(t["icao"], t["ts"], t["kind"])
t = {k: v[keep] for k, v in t.items()}
print(f"{day}: {n_raw} transitions in box, {len(t['lat'])} after dropping single-report blips, "
      f"{len(set(t['icao']))} aircraft")
b = L.bootstrap_region(t["lat"], t["lon"], t["alt_m"], n_boot=100)
print("single NLS:", {k: round(v, 2) if isinstance(v, float) else v for k, v in b.items() if k != "boot"})
for i, m in enumerate(L.fit_multi(t["lat"], t["lon"], t["alt_m"]), 1):
    print(f"  jammer {i}: ({m['lat']:.2f}, {m['lon']:.2f}) inliers {m['inliers']} rms {m['rms_km']:.1f} km")
rep = locate.load_reports(day, bbox, max_n=8000)
if rep["bad"].sum() > 30:
    o = locate.fit(rep, bbox, coarse=0.5, fine=0.1)
    print("old likelihood:", {k: round(v, 2) if isinstance(v, float) else v for k, v in o.items()})
    print("distance old vs new: %.0f km" % float(L.haversine_km(o["lat"], o["lon"], b["lat"], b["lon"])))
print("no ground truth: treat as an estimate only")
multi = L.fit_multi(t["lat"], t["lon"], t["alt_m"])
res = {"day": day.isoformat(), "bbox": bbox, "transitions_raw": n_raw, "transitions_clean": int(len(t["lat"])), "aircraft": len(set(t["icao"])),
       "single": {k: v for k, v in b.items() if k != "boot"}, "multi": multi}
if rep["bad"].sum() > 30:
    res["old"] = o
    res["old_vs_new_km"] = float(L.haversine_km(o["lat"], o["lon"], b["lat"], b["lon"]))
out = Path(__file__).resolve().parents[1] / "docs" / "assets" / "data" / "localisation_real.json"
out.write_text(json.dumps(res, indent=1, default=float), encoding="utf-8", newline="\n")

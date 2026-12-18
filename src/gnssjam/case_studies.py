"""Case studies: for each named region, coverage, interference level over time, events, spoofing flags,
localisation and the sources, from the processed days.

Boxes are ours (region_coverage.REGIONS) and are drawn only to summarise; the sources name regions, they do not draw them.
Days: every day in data/processed/days (12 to 22 June 2025 and 5 November 2025 at the time of writing). Days
without an aircraft verdict file (5 November 2025) are not filtered for faulty transponders.

Level of interference on a day = aircraft-weighted share of degraded aircraft over the judged hexagons (5 or more aircraft)
of the box, and the number of red hexagons (over 10%). Controls use the same numbers over the same days.

Usage:  python -m gnssjam.case_studies       (writes docs/assets/data/case_studies.json)
"""

import json
from datetime import date

import h3

from gnssjam import labels, locate_nls, sensitivity, spoof_report
from gnssjam.backfill import DAYS_DIR
from gnssjam.config import DOCS_DIR, MIN_AIRCRAFT_PER_HEX, RED_PCT
from gnssjam.region_coverage import REGIONS, box_cells

# case study -> {box name: bounds (lat_min, lat_max, lon_min, lon_max)}
STUDIES = {
    "baltic": {"Baltic": REGIONS["Baltic"]},
    "emed_mideast": {"Eastern Mediterranean": REGIONS["Eastern Mediterranean"], "Strait of Hormuz": REGIONS["Strait of Hormuz"]},
    "black_sea": {"Black Sea": REGIONS["Black Sea"]},
    "india": {"Delhi IGI": REGIONS["Delhi IGI"], "Amritsar / Jammu": REGIONS["Amritsar / Jammu"]},
}
CONTROL_BOXES = {"Contiguous US": (25.0, 49.0, -125.0, -67.0), "Iberia and France": (36.0, 50.0, -9.0, 8.0),
                 "Germany": REGIONS["Germany (comparison)"]}
# other Indian airports, 1 degree boxes around each, as comparable regions for Delhi
INDIA_OTHERS = {"Mumbai": (18.1, 20.1, 71.9, 73.9), "Kolkata": (21.7, 23.7, 87.4, 89.4), "Hyderabad": (16.2, 18.2, 77.4, 79.4),
                "Bangalore": (12.2, 14.2, 76.7, 78.7), "Chennai": (12.0, 14.0, 79.2, 81.2)}


def processed_days():
    return sorted(date.fromisoformat(p.name) for p in DAYS_DIR.iterdir() if (p / "ac_hex_hour.parquet").exists())


def level(series, box, day):
    """(share of aircraft degraded in judged hexagons, red hexagons, judged hexagons) for a box and day."""
    cells = box_cells(box)
    num = den = red = judged = 0
    for h in cells:
        v = series.get(h, {}).get(day)
        if v and v[1] >= MIN_AIRCRAFT_PER_HEX:
            num += v[0] * v[1]
            den += v[1]
            judged += 1
            red += v[0] > RED_PCT
    return (round(num / den, 2) if den else None), red, judged


def full_res_jumps(day, box):
    """Distinct aircraft with an impossible-speed jump inside box on a backfilled day (full-resolution track data).

    Only days with a real jumps table (12 June and 5 November 2025) give a number, others None. Test addresses, shared-address
    jumps over 3,000 km and network-computed positions are excluded, as in spoofing.py."""
    from gnssjam import db
    from gnssjam.spoofing import MAX_JUMP_KM, PLACEHOLDER_ICAOS, TRUSTED_SOURCES

    path = DAYS_DIR / day.isoformat() / "jumps.parquet"
    if not path.exists() or day not in LOCALISE_DAYS:
        return None
    la0, la1, lo0, lo1 = box
    bad = ", ".join(f"'{i}'" for i in sorted(PLACEHOLDER_ICAOS))
    ok = ", ".join(f"'{i}'" for i in sorted(TRUSTED_SOURCES))
    km = ("12742 * asin(sqrt(least(1.0, pow(sin(radians(lat1 - lat0) / 2), 2) + cos(radians(lat1)) * cos(radians(lat0)) "
          "* pow(sin(radians(lon1 - lon0) / 2), 2))))")
    r = db.connect().execute(f"""select count(distinct icao) from (select *, {km} as km from read_parquet('{path.as_posix()}'))
        where lat1 between {la0} and {la1} and lon1 between {lo0} and {lo1} and km <= {MAX_JUMP_KM} and icao not in ({bad})
          and (source in ({ok}) or source is null)""").fetchone()
    return int(r[0])


def box_of(hx, boxes):
    lat, lon = h3.cell_to_latlng(hx)
    return [n for n, (a, b, c, d) in boxes.items() if a <= lat <= b and c <= lon <= d]


def build():
    days = processed_days()
    con = sensitivity.load(days)
    series = sensitivity.hex_days(con, 8, 0.5)
    cov = json.loads((DOCS_DIR / "assets" / "data" / "region_coverage.json").read_text(encoding="utf-8"))["days"]
    spoof = spoof_report.hex_days()
    scanned = {d for d, _ in spoof}  # days the spoofing scan has run on; others are unknown, not zero
    rows = labels.read_incidents()
    out = {"days": [d.isoformat() for d in days], "studies": {}, "controls": {}}
    for name, box in CONTROL_BOXES.items():
        out["controls"][name] = {d.isoformat(): level(series, box, d)[0] for d in days}
    ev = _events()
    for study, boxes in STUDIES.items():
        entry = {"boxes": {}, "sources": [r["id"] for r in rows if r["case_study"] == study]}
        for bname, box in boxes.items():
            per_day = {}
            for d in days:
                lvl, red, judged = level(series, box, d)
                c = cov.get(bname, {}).get(d.isoformat())
                sp = (sum(spoof_report.suspected(r) for (dd, hx), r in spoof.items() if dd == d and box_of(hx, {bname: box}))
                      if d in scanned else None)
                per_day[d.isoformat()] = {"degraded_pct": lvl, "red_hexes": red, "judged_hexes": judged, "suspected_spoofing_hexes": sp, "jump_aircraft_full_res": full_res_jumps(d, box),
                                          "coverage": c and {k: c[k] for k in ("no_coverage_pct", "too_few_pct", "judged_pct", "reports")}}
            entry["boxes"][bname] = {"bounds": list(box), "per_day": per_day, "localisation": [localise_box(d, box) for d in LOCALISE_DAYS],
                                     "events": [e for e in ev if any(box_of(h, {bname: box}) for h in e["hexes"])]}
        out["studies"][study] = entry
    out["india_others"] = {n: {d.isoformat(): level(series, b, d)[0] for d in days} for n, b in INDIA_OTHERS.items()}
    return out


LOCALISE_DAYS = [date(2025, 6, 12), date(2025, 11, 5)]  # days with full-resolution transition tables
PAD_DEG = 4.0  # transitions up to about 400 km outside the box can belong to a jammer inside it


MIN_BOOT = 12  # transitions needed near a cluster before a bootstrap region is reported


def _near(t, m, tol_km=45.0):
    """Transitions whose horizon circle passes within tol_km (3 sigma) of the cluster estimate."""
    d = locate_nls.haversine_km(t["lat"], t["lon"], m["lat"], m["lon"])
    return abs(d - locate_nls.horizon_km(t["alt_m"])) < tol_km


def localise_box(day, box, pad=PAD_DEG):
    """Transition-point localisation for one box and day. Returns None when too few transitions.

    Estimates only: strong-jammer assumption, no ground truth. The box itself is where the result is searched, so
    estimates outside it are dropped."""
    la0, la1, lo0, lo1 = box
    t = locate_nls.load_transitions(day, (la0 - pad, la1 + pad, lo0 - pad * 1.5, lo1 + pad * 1.5))
    keep = locate_nls.drop_blips(t["icao"], t["ts"], t["kind"])
    t = {k: v[keep] for k, v in t.items()}
    out = {"day": day.isoformat(), "transitions": int(len(t["lat"])), "aircraft": len(set(t["icao"])), "clusters": []}
    if len(t["lat"]) < 12:
        return out
    single = locate_nls.fit_nls(t["lat"], t["lon"], t["alt_m"])
    out["single_rms_km"] = round(single["rms_km"], 1)
    for m in locate_nls.fit_multi(t["lat"], t["lon"], t["alt_m"]):
        inside = la0 <= m["lat"] <= la1 and lo0 <= m["lon"] <= lo1
        near = _near(t, m)
        radius = None
        if near.sum() >= MIN_BOOT:
            b = locate_nls.bootstrap_region(t["lat"][near], t["lon"][near], t["alt_m"][near], n_boot=60)
            radius = round(b["radius_km"], 0)
        out["clusters"].append({"lat": round(m["lat"], 2), "lon": round(m["lon"], 2), "inliers": m["inliers"], "rms_km": round(m["rms_km"], 1),
                                "radius90_km": radius, "inside_box": bool(inside)})
    return out


def _events():
    import duckdb

    r = duckdb.sql(f"select id, start, \"end\", n_hexes, peak_pct, aircraft, hexes from '{(DOCS_DIR.parent / 'data' / 'demo' / 'events.parquet').as_posix()}'").fetchall()
    return [{"id": i, "start": s.isoformat(), "end": e.isoformat(), "n_hexes": n, "peak_pct": round(p, 1), "aircraft": a, "hexes": json.loads(h)}
            for i, s, e, n, p, a, h in r]


def main():
    data = build()
    for st in data["studies"].values():
        for b in st["boxes"].values():  # keep the file small: event hexes are not needed after matching
            for e in b["events"]:
                e.pop("hexes", None)
    path = DOCS_DIR / "assets" / "data" / "case_studies.json"
    path.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    for sname, st in data["studies"].items():
        for bname, b in st["boxes"].items():
            vals = [(d, v["degraded_pct"]) for d, v in b["per_day"].items()]
            print(f"{sname:13s} {bname:22s} events {len(b['events']):2d}  ", " ".join(f"{d[5:]}:{'-' if p is None else p}" for d, p in vals))
    print("controls:", {k: [v for v in d.values()][:3] for k, d in data["controls"].items()})


if __name__ == "__main__":
    main()

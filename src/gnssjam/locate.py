"""Jammer localization: estimate WHERE a ground jammer is, with an uncertainty radius.

Physical idea
-------------
A jammer on the ground radiates in the GNSS L1 band (GPS L1, Galileo E1, BeiDou B1C ...). An aircraft
receiver is hit when the jammer is within radio line of sight and strong enough. Line of sight to a
ground transmitter grows with the square root of the aircraft's height (radio horizon, d ~ 3.57*sqrt(h_m)
km for a normal atmosphere). So:
  * low aircraft are only affected when close to the jammer,
  * high aircraft are affected from much farther away.
That is the "altitude onset" clue: at a given altitude the affected/unaffected boundary is a circle
around the jammer whose radius grows like sqrt(altitude).

Model (all assumptions, see docs/LEARNING.md)
---------------------------------------------
1. ONE stationary, isotropic ground jammer inside the search box.
2. Aircraft at height h_i and distance d_i is degraded with probability
       p_i = eps + (pmax - eps) * sigmoid((k*sqrt(h_i) - d_i) / SOFT_KM)
   k (km per sqrt(m)) is the unknown "strength"; eps = background degraded rate (0.02).
3. Terrain, antenna patterns, jammer power changes and several jammers are ignored.
4. Reports from the same aircraft are strongly correlated, so each aircraft counts as ONE independent
   observation: the log-likelihood is scaled by n_aircraft / n_reports. Without this the confidence
   region would be absurdly small.

Estimate = grid search maximising the likelihood over (lat, lon, k). The uncertainty region is the set of
grid points within CHI2_95 / 2 log-likelihood units of the maximum (likelihood-ratio region); we report
the radius of the circle with the same area, plus the baseline weighted centroid for comparison.

Usage:  python -m gnssjam.locate 2025-06-15 54 57 17 25     (day lat_min lat_max lon_min lon_max)
        python -m gnssjam.locate validate                   (simulation study)
"""

import sys
from datetime import date

import numpy as np

from gnssjam import db
from gnssjam.config import DEGRADED_NACP_BELOW, PROCESSED_DIR

EPS, PMAX, SOFT_KM = 0.02, 0.95, 15.0
K_GRID = np.array([1.5, 2.5, 3.5, 5, 7, 10, 14])  # km per sqrt(metre)
CHI2_95_2DOF = 5.99  # 95% region for 2 free parameters (lat, lon)
KM_PER_DEG = 111.2


def load_reports(day, bbox, hours=(0, 24), max_n=15000, seed=0, exclude_faulty=True):
    """Airborne reports in bbox=(lat_min, lat_max, lon_min, lon_max): arrays lat, lon, alt_m, bad, icao."""
    la0, la1, lo0, lo1 = bbox
    f = (PROCESSED_DIR / f"adsb_{day:%Y-%m-%d}.parquet").as_posix()
    ac = (PROCESSED_DIR / f"aircraft_{day:%Y-%m-%d}.parquet").as_posix()
    flt = f"and icao not in (select icao from read_parquet('{ac}') where verdict = 'faulty')" if exclude_faulty else ""
    r = db.connect().execute(f"""
        select lat, lon, coalesce(alt_baro_ft, alt_geom_ft) * 0.3048 as alt_m, (nac_p < {DEGRADED_NACP_BELOW})::int as bad, icao
        from read_parquet('{f}')
        where not on_ground and nac_p is not null and lat between {la0} and {la1} and lon between {lo0} and {lo1}
          and hour(ts) >= {hours[0]} and hour(ts) < {hours[1]} and alt_baro_ft is not null {flt}""").fetchnumpy()
    n = len(r["lat"])
    idx = np.random.default_rng(seed).choice(n, min(n, max_n), replace=False) if n else np.array([], int)
    return {k: v[idx] for k, v in r.items()}


def weighted_centroid(rep):
    """Baseline: average position of the degraded reports. Biased toward where planes happen to fly."""
    m = rep["bad"] == 1
    return float(rep["lat"][m].mean()), float(rep["lon"][m].mean())


def _dist_km(lat, lon, lat0, lon0):
    dx = (lon - lon0) * KM_PER_DEG * np.cos(np.radians(lat0))
    dy = (lat - lat0) * KM_PER_DEG
    return np.hypot(dx, dy)


def _loglik_grid(rep, lats, lons):
    """Log-likelihood on a lat x lon x k grid (max over k is taken afterwards)."""
    h = np.sqrt(np.clip(rep["alt_m"], 500, None))
    bad = rep["bad"].astype(float)
    scale = len(set(rep["icao"])) / len(bad)  # each aircraft counts once (assumption 4)
    out = np.empty((len(lats), len(lons), len(K_GRID)))
    for i, la in enumerate(lats):
        for j, lo in enumerate(lons):
            d = _dist_km(rep["lat"], rep["lon"], la, lo)
            for q, k in enumerate(K_GRID):
                p = EPS + (PMAX - EPS) / (1 + np.exp(-(k * h - d) / SOFT_KM))
                out[i, j, q] = np.sum(bad * np.log(p) + (1 - bad) * np.log(1 - p))
    return out * scale


def fit(rep, bbox, coarse=0.25, fine=0.05):
    """Return dict with lat, lon, k, radius_km (95% region), n_reports, n_aircraft, n_bad."""
    la0, la1, lo0, lo1 = bbox
    lats, lons = np.arange(la0, la1 + 1e-9, coarse), np.arange(lo0, lo1 + 1e-9, coarse)
    ll = _loglik_grid(rep, lats, lons).max(axis=2)
    i, j = np.unravel_index(ll.argmax(), ll.shape)
    # refine around the coarse optimum
    lats2 = np.arange(lats[i] - 1.0, lats[i] + 1.0 + 1e-9, fine)
    lons2 = np.arange(lons[j] - 1.5, lons[j] + 1.5 + 1e-9, fine)
    full = _loglik_grid(rep, lats2, lons2)
    ll2 = full.max(axis=2)
    a, b = np.unravel_index(ll2.argmax(), ll2.shape)
    k_best = float(K_GRID[full[a, b].argmax()])
    inside = ll2 >= ll2.max() - CHI2_95_2DOF / 2
    cell_km2 = (fine * KM_PER_DEG) ** 2 * np.cos(np.radians(lats2[a]))
    radius = float(np.sqrt(inside.sum() * cell_km2 / np.pi))
    radius = max(radius, fine * KM_PER_DEG)  # never smaller than the grid spacing
    return {"lat": float(lats2[a]), "lon": float(lons2[b]), "k": k_best, "radius_km": radius,
            "n_reports": len(rep["bad"]), "n_aircraft": len(set(rep["icao"])), "n_bad": int(rep["bad"].sum())}


def validate(trials=10, seed=1, misspecified=False):
    """Simulation: take REAL flight geometry over the Baltic, place a fake jammer, regenerate the bad flags,
    and see whether fit() recovers it. Reports error and 95%-region coverage.

    The search box is deliberately NOT centred on the truth (random offset), otherwise the grid would
    contain the answer exactly. misspecified=True generates data with a 3x softer jamming edge and a 5% background
    rate, i.e. a world that differs from the model assumptions."""
    soft, eps = (45.0, 0.05) if misspecified else (SOFT_KM, EPS)
    rng = np.random.default_rng(seed)
    day = date(2025, 6, 15)
    bbox = (50.0, 58.0, 8.0, 24.0)
    base = load_reports(day, bbox, hours=(6, 12), max_n=12000)
    errs, cover, cen_errs = [], 0, []
    for _ in range(trials):
        # keep the jammer well inside the box so the whole influence area is observed
        tl, tn = rng.uniform(52, 56), rng.uniform(11, 20)
        k = float(rng.choice([2.5, 3.5, 5]))
        d = _dist_km(base["lat"], base["lon"], tl, tn)
        p = eps + (PMAX - eps) / (1 + np.exp(-(k * np.sqrt(np.clip(base["alt_m"], 500, None)) - d) / soft))
        rep = dict(base, bad=(rng.random(len(p)) < p).astype(int))
        if rep["bad"].sum() < 50:
            continue
        oy, ox = rng.uniform(-1.3, 1.3), rng.uniform(-2.0, 2.0)  # truth is NOT at the box centre
        est = fit(rep, (tl + oy - 2.0, tl + oy + 2.0, tn + ox - 3.0, tn + ox + 3.0), coarse=0.25)
        err = float(_dist_km(est["lat"], est["lon"], tl, tn))
        cla, clo = weighted_centroid(rep)
        errs.append(err)
        cen_errs.append(float(_dist_km(cla, clo, tl, tn)))
        cover += err <= est["radius_km"]
        print(f"truth=({tl:.2f},{tn:.2f}) k={k}  est=({est['lat']:.2f},{est['lon']:.2f}) k={est['k']}  "
              f"err={err:5.1f} km  radius95={est['radius_km']:5.1f} km  centroid_err={cen_errs[-1]:6.1f} km")
    n = len(errs)
    print(f"\n{n} trials: median error {np.median(errs):.1f} km (centroid baseline {np.median(cen_errs):.1f} km), "
          f"95% region covered truth in {cover}/{n}")
    return errs, cen_errs, cover, n


if __name__ == "__main__":
    if sys.argv[1] == "validate":
        validate(misspecified="--misspecified" in sys.argv)
    else:
        day = date.fromisoformat(sys.argv[1])
        bbox = tuple(float(x) for x in sys.argv[2:6])
        rep = load_reports(day, bbox)
        est = fit(rep, bbox)
        cla, clo = weighted_centroid(rep)
        print(est)
        print(f"weighted centroid of degraded reports: ({cla:.2f}, {clo:.2f})")

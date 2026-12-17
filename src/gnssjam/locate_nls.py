"""Localisation from transition points: non-linear least squares on radio-horizon circles.

Idea (Schaefer et al., ION GNSS+ 2023, "Jammer on the Horizon"): when an aircraft flies into or out of a strong
jammer's reach, its integrity drops or recovers at the edge of the jammer's radio horizon. The line of sight is
reciprocal, so the jammer lies on a circle around the aircraft at that moment, of radius

    R = 4.12 * (sqrt(h_aircraft) + sqrt(h_jammer))   kilometres, heights in metres.

Several such circles intersect near the jammer. Here the position is fitted by non-linear least squares:

    minimise  sum_i rho( (d_i(x, y) - s * R_i) / sigma_i )

d_i is the distance from the candidate position to transition i. s is how much of the full horizon the jammer
reaches (1 = strong jammer, as Schaefer assume; less for a weak one). rho is a soft-L1 loss, so a wrong transition
(a faulty receiver, a second jammer) pulls the fit less than it would in plain least squares.

This differs from the Stanford NLLS method (Liu et al., NAVIGATION 72(3), 2025), which fits every ADS-B point of an
affected aircraft by NIC-derived received power through a free-space model, and solves for location and power. The
method here uses only the transition points, needs no power model and can run on sparse traffic. It shares the
Stanford method's use of Earth-curvature line of sight and a non-linear least squares solve, and nothing else.
See docs/LOCALISATION_LITERATURE.md for what was read of each.

Assumptions: one static jammer; omnidirectional and strong enough to deny out to its horizon (or a fitted fraction
s of it); standard atmosphere, flat terrain; each transition is a horizon crossing. It fails with several jammers
(circles from different jammers intersect in false places) and with a weak jammer if s is fixed at 1.
"""

import numpy as np
from scipy.optimize import least_squares

KM_PER_DEG = 111.2
HORIZON_K = 4.12  # km per sqrt(metre), for a 4/3 Earth radius


def horizon_km(alt_m, jammer_height_m=10.0):
    return HORIZON_K * (np.sqrt(np.clip(alt_m, 0, None)) + np.sqrt(jammer_height_m))


def _xy(lat, lon, lat0, lon0):
    return (lon - lon0) * KM_PER_DEG * np.cos(np.radians(lat0)), (lat - lat0) * KM_PER_DEG


def to_latlon(x, y, lat0, lon0):
    return lat0 + y / KM_PER_DEG, lon0 + x / (KM_PER_DEG * np.cos(np.radians(lat0)))


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * np.arcsin(np.sqrt(a))


def fit_nls(lat, lon, alt_m, sigma_km=15.0, fit_scale=False, scale_bounds=(0.3, 1.1), n_starts=24, seed=0):
    """Fit one jammer to transition points. Returns dict(lat, lon, scale, rms_km, n, cost) or None.

    sigma_km is the expected size of the residual (boundary uncertainty from the gap between reports plus the
    horizon model). Start points: the points themselves are not used, a coarse ring of starts around their centre
    is, because the cost has local minima (a circle intersects in two places)."""
    lat, lon, alt_m = (np.asarray(a, float) for a in (lat, lon, alt_m))
    if len(lat) < 3:
        return None
    lat0, lon0 = float(np.median(lat)), float(np.median(lon))
    R = horizon_km(alt_m)
    sig = np.full(len(lat), sigma_km) if np.isscalar(sigma_km) else np.asarray(sigma_km, float)

    def resid(p):  # great-circle distances: circles are ~400 km wide, so a flat map would bend them
        s = p[2] if fit_scale else 1.0
        return (haversine_km(lat, lon, p[0], p[1]) - s * R) / sig

    rng = np.random.default_rng(seed)
    span_deg = max(float(np.ptp(lat)), float(np.ptp(lon)) * np.cos(np.radians(lat0)), 1.0)
    best = None
    for _ in range(n_starts):
        p0 = [lat0 + rng.uniform(-span_deg, span_deg), lon0 + rng.uniform(-span_deg, span_deg) / np.cos(np.radians(lat0)), 0.8]
        lo = [lat0 - 15, lon0 - 25, scale_bounds[0]]
        hi = [lat0 + 15, lon0 + 25, scale_bounds[1]]
        p0[0] = float(np.clip(p0[0], lo[0] + 1e-6, hi[0] - 1e-6))
        p0[1] = float(np.clip(p0[1], lo[1] + 1e-6, hi[1] - 1e-6))
        r = least_squares(resid, p0, loss="soft_l1", f_scale=1.0, bounds=(lo, hi))
        if best is None or r.cost < best.cost:
            best = r
    la, lo_ = best.x[0], best.x[1]
    res = resid(best.x) * sig
    return {"lat": float(la), "lon": float(lo_), "scale": float(best.x[2]) if fit_scale else 1.0,
            "rms_km": float(np.sqrt(np.mean(res**2))), "n": int(len(lat)), "cost": float(best.cost)}


def simulate_transitions(truth, scale=1.0, n_aircraft=60, box=(-6.0, 6.0, -9.0, 9.0), noise_km=8.0, horizon_noise=0.05,
                         seed=0, step_s=60, speed_kt=450):
    """Straight-line aircraft across a box around the truth; returns transition points (lat, lon, alt_m, kind).

    Each aircraft is degraded whenever its distance to the jammer is below scale * horizon(altitude), with a few
    percent noise on the horizon. Reports are one per step_s, and a transition is placed half-way between the two
    reports around the change, plus noise_km of position noise. Aircraft that never enter the range give no points."""
    rng = np.random.default_rng(seed)
    tl, tn = truth
    out = []
    for _ in range(n_aircraft):
        la0, lo0 = tl + rng.uniform(box[0], box[1]), tn + rng.uniform(box[2], box[3])
        hdg = rng.uniform(0, 2 * np.pi)
        alt = rng.uniform(25000, 40000) * 0.3048
        step_km = speed_kt * 1.852 * step_s / 3600
        k = np.arange(-60, 61)
        la = la0 + k * step_km * np.cos(hdg) / KM_PER_DEG
        lo = lo0 + k * step_km * np.sin(hdg) / (KM_PER_DEG * np.cos(np.radians(tl)))
        d = haversine_km(la, lo, tl, tn)
        bad = d < scale * horizon_km(alt) * (1 + horizon_noise * rng.standard_normal())
        for i in np.nonzero(bad[1:] != bad[:-1])[0]:
            mla, mlo = (la[i] + la[i + 1]) / 2, (lo[i] + lo[i + 1]) / 2
            mla += rng.normal(0, noise_km) / KM_PER_DEG
            mlo += rng.normal(0, noise_km) / (KM_PER_DEG * np.cos(np.radians(tl)))
            out.append((mla, mlo, alt, "lost" if bad[i + 1] else "recovered"))
    return out


def load_transitions(day, bbox, min_alt_ft=15000, max_gap_s=120):
    """Real transitions inside bbox=(lat_min, lat_max, lon_min, lon_max) from a backfilled day.

    The boundary is taken as the midpoint between the previous report and the one after the change. Low aircraft
    are dropped because their horizon is short and ground clutter matters more."""
    from gnssjam import db
    from gnssjam.config import PROCESSED_DIR

    la0, la1, lo0, lo1 = bbox
    p = (PROCESSED_DIR / "days" / f"{day:%Y-%m-%d}" / "transitions.parquet").as_posix()
    r = db.connect().execute(f"""
        select (lat + prev_lat) / 2 as lat, (lon + prev_lon) / 2 as lon, alt_baro_ft * 0.3048 as alt_m, kind, ts
        from read_parquet('{p}')
        where prev_lat is not null and epoch(ts) - epoch(prev_ts) <= {max_gap_s}
          and alt_baro_ft >= {min_alt_ft} and lat between {la0} and {la1} and lon between {lo0} and {lo1}""").fetchnumpy()
    return r

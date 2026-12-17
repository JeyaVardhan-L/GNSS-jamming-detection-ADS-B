"""Simple, explainable spoofing checks.

NACp cannot tell spoofing from nothing: a receiver fed a convincing fake still reports high accuracy. So these
checks look at the track itself instead of the accuracy value. Each one asks a question a person could ask
by looking at the data, and returns the evidence for the answer.

    1. jumps          Did the aircraft move faster than any aircraft can, or faster than it says it is moving?
    2. altitude       Does its GNSS altitude disagree with its barometric altitude by much more than its
                      neighbours' do? (Weather moves everyone's barometric altitude together, so neighbours cancel it.)
    3. clusters       Do several aircraft report almost the same place at the same minute? Real aircraft keep apart.
       rings          Do the reported positions of many aircraft lie on one circle? A spoofer that places
                      victims at a fixed distance from its antenna produces that.
    4. confident      Is any of the above true while the aircraft reports good NACp? That is the dangerous case.

Only fields that exist in the adsb.lol data are used: time, latitude, longitude, ground speed, barometric
altitude, geometric altitude, NACp, NIC, and the position source. Positions from multilateration and TIS-B
are ignored, because they are computed by the network, not the aircraft, and jump for their own reasons.

Nothing here proves spoofing. A flag means "this looks wrong in a way jamming alone would not explain", and the
reasons say which check fired.
"""

import math
from dataclasses import dataclass, field

import numpy as np

from gnssjam.config import DEGRADED_NACP_BELOW
from gnssjam.extract import distance_km

TRUSTED_SOURCES = {"adsb_icao", "adsb_other", "adsr_icao", "adsr_other"}  # position sent by the aircraft itself

MAX_PLAUSIBLE_KT = 1000.0   # faster than this is not a civil aircraft
SPEED_MISMATCH_KT = 300.0   # implied speed this far from the reported ground speed is inconsistent
MIN_JUMP_KM = 10.0
MAX_JUMP_KM = 3000.0        # a jump this long within 5 minutes is two aircraft sharing one address or bad data, not a spoofed position
PLACEHOLDER_ICAOS = {"123456", "999999", "000000", "111111", "ffffff", "abcdef", "aaaaaa"}  # test or default transponder addresses shared by many aircraft
MAX_STEP_S = 300            # points further apart than this are not consecutive
ALT_DIVERGE_FT = 1000.0     # own GNSS-minus-barometric difference vs the neighbours' median
MIN_PEERS = 5
CLUSTER_KM = 1.0
CLUSTER_MIN_AIRCRAFT = 5
RING_MIN_POINTS = 8
RING_MAX_REL_SPREAD = 0.05  # radius spread relative to the radius
RING_MIN_ARC_DEG = 200.0
GOOD_NACP = DEGRADED_NACP_BELOW   # NACp at or above this claims good accuracy


@dataclass
class Evidence:
    """Result of one check."""
    fired: bool
    detail: str = ""
    values: dict = field(default_factory=dict)


def implied_speed_kt(ts, lat, lon):
    """Speed implied by consecutive positions: (km, seconds, knots) arrays of length n-1."""
    ts, lat, lon = (np.asarray(a, float) for a in (ts, lat, lon))
    km = np.array([distance_km(lat[i], lon[i], lat[i + 1], lon[i + 1]) for i in range(len(ts) - 1)])
    dt = np.diff(ts)
    with np.errstate(divide="ignore", invalid="ignore"):
        kt = np.where(dt > 0, km / 1.852 / (dt / 3600.0), np.inf)
    return km, dt, kt


def check_jumps(ts, lat, lon, gs_kt=None, source=None) -> Evidence:
    """Impossible movement between consecutive reports.

    Fires if a step of at least MIN_JUMP_KM implies more than MAX_PLAUSIBLE_KT, or implies a speed that differs
    from the reported ground speed by more than SPEED_MISMATCH_KT while also being above 600 kt.
    """
    n = len(ts)
    if source is not None:
        keep = np.array([s in TRUSTED_SOURCES for s in source])
        ts, lat, lon = (np.asarray(a)[keep] for a in (ts, lat, lon))
        gs_kt = None if gs_kt is None else np.asarray(gs_kt, float)[keep]
        n = len(ts)
    if n < 2:
        return Evidence(False, "too few trusted positions")
    km, dt, kt = implied_speed_kt(ts, lat, lon)
    ok = (dt > 0) & (dt <= MAX_STEP_S) & (km >= MIN_JUMP_KM) & (km <= MAX_JUMP_KM)
    too_fast = ok & (kt > MAX_PLAUSIBLE_KT)
    mismatch = np.zeros_like(too_fast)
    if gs_kt is not None:
        g = np.asarray(gs_kt, float)[1:]
        mismatch = ok & np.isfinite(g) & (kt > 600) & (np.abs(kt - g) > SPEED_MISMATCH_KT)
    hit = too_fast | mismatch
    if not hit.any():
        return Evidence(False)
    i = int(np.argmax(np.where(hit, kt, -1)))
    return Evidence(True, f"{int(hit.sum())} jump(s); worst {kt[i]:.0f} kt over {km[i]:.0f} km in {dt[i]:.0f} s",
                    {"n": int(hit.sum()), "worst_kt": float(kt[i]), "km": float(km[i]), "index": i + 1})


def check_altitude(own_diff_ft: float, peer_diffs_ft) -> Evidence:
    """GNSS-minus-barometric altitude against the neighbours at the same place and time."""
    peers = np.asarray([p for p in peer_diffs_ft if p is not None and np.isfinite(p)], float)
    if own_diff_ft is None or not np.isfinite(own_diff_ft) or len(peers) < MIN_PEERS:
        return Evidence(False, "not enough neighbours to compare")
    med = float(np.median(peers))
    mad = float(np.median(np.abs(peers - med))) * 1.4826
    gap = abs(own_diff_ft - med)
    limit = max(ALT_DIVERGE_FT, 4 * mad)
    return Evidence(gap > limit, f"differs from {len(peers)} neighbours by {gap:.0f} ft (limit {limit:.0f})",
                    {"gap_ft": gap, "limit_ft": limit, "neighbour_median_ft": med})


def check_clusters(lat, lon, min_aircraft=CLUSTER_MIN_AIRCRAFT, radius_km=CLUSTER_KM) -> list:
    """Aircraft reporting nearly the same position at the same minute.

    Takes one position per aircraft for a single minute. Returns lists of indices, one per cluster."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    n, seen, out = len(lat), set(), []
    for i in range(n):
        if i in seen:
            continue
        near = [j for j in range(n) if distance_km(lat[i], lon[i], lat[j], lon[j]) <= radius_km]
        if len(near) >= min_aircraft:
            out.append(near)
            seen.update(near)
    return out


def check_ring(lat, lon) -> Evidence:
    """Do these reported positions lie on one circle? Least-squares circle fit in a local flat frame."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    if len(lat) < RING_MIN_POINTS:
        return Evidence(False, "too few points")
    k = 111.32
    x = (lon - lon.mean()) * k * math.cos(math.radians(lat.mean()))
    y = (lat - lat.mean()) * k
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    sol, *_ = np.linalg.lstsq(A, x**2 + y**2, rcond=None)
    cx, cy = sol[0], sol[1]
    r2 = sol[2] + cx**2 + cy**2
    if r2 <= 0:
        return Evidence(False, "no circle fits")
    r = math.sqrt(r2)
    dist = np.hypot(x - cx, y - cy)
    spread = float(dist.std() / r)
    ang = np.sort(np.degrees(np.arctan2(y - cy, x - cx)))
    gaps = np.diff(np.r_[ang, ang[0] + 360])
    arc = 360.0 - float(gaps.max())
    fired = spread < RING_MAX_REL_SPREAD and arc >= RING_MIN_ARC_DEG and r > 1.0
    return Evidence(fired, f"circle radius {r:.0f} km, spread {100 * spread:.1f}%, arc {arc:.0f} degrees",
                    {"radius_km": r, "rel_spread": spread, "arc_deg": arc})


def confident_but_wrong(evidence: dict, nac_p, nic=None) -> bool:
    """Any physical-inconsistency check fired while the aircraft claims good accuracy."""
    claims_good = nac_p is not None and nac_p >= GOOD_NACP
    return bool(claims_good and any(e.fired for e in evidence.values()))


def assess(jumps: Evidence | None = None, altitude: Evidence | None = None, cluster: bool = False,
           ring: Evidence | None = None, nac_p=None, nic=None) -> dict:
    """Combine the checks for one aircraft into a suspected-spoofing flag with its reasons."""
    evidence = {"jump": jumps, "altitude": altitude, "ring": ring}
    evidence = {k: v for k, v in evidence.items() if v is not None}
    reasons = [f"{k}: {v.detail}" for k, v in evidence.items() if v.fired]
    if cluster:
        reasons.append("cluster: several aircraft report the same position")
    wrong = confident_but_wrong(dict(evidence, **({"cluster": Evidence(True)} if cluster else {})), nac_p, nic)
    if wrong:
        reasons.append(f"confident but wrong: reports NACp {nac_p} while the above holds")
    return {"suspected": bool(reasons), "n_checks": len(reasons) - int(wrong), "confident_but_wrong": wrong, "reasons": reasons}

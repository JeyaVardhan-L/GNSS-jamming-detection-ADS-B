"""Turn one aircraft's full-resolution trace into the three things the backfill keeps.

Raw files are deleted straight after processing, so everything later analyses need has to be taken out now:

    points       one report per minute (same sampling as parse.py), used for the hex aggregation
    transitions  places where an aircraft LOSES or RECOVERS integrity (NACp crosses the threshold),
                 at full resolution. These boundary points are what jammer localisation fits.
    jumps        consecutive positions that would need an impossible speed, a candidate spoofing symptom
"""

import gzip
import json
import math

from gnssjam.config import DEGRADED_NACP_BELOW
from gnssjam.parse import _code, _num

MAX_GAP_S = 120          # two points further apart than this are not "consecutive"
JUMP_KT = 1200.0         # implied speed above this is implausible for the aircraft we care about
JUMP_MIN_KM = 10.0       # ignore tiny position noise


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742.0 * math.asin(min(1.0, math.sqrt(a)))


def extract_trace(raw: bytes, t_min: float, t_max: float, step_s: int = 60):
    """Return (points, transitions, jumps) lists of tuples for one aircraft file."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    d = json.loads(raw)
    icao, t0 = d["icao"], d["timestamp"]
    points, transitions, jumps = [], [], []
    nic = nac = ver = None
    last_bucket = None
    prev = None       # (ts, lat, lon) of the previous airborne position
    prev_state = None  # (ts, lat, lon, degraded, nac) of the previous airborne point with a NACp
    for p in d["trace"]:
        det = p[8]
        if isinstance(det, dict):
            nic, nac, ver = _code(det.get("nic")), _code(det.get("nac_p")), det.get("version")
        lat, lon, alt = p[1], p[2], p[3]
        ts = t0 + p[0]
        if lat is None or lon is None or not (t_min <= ts < t_max):
            continue
        ground = alt == "ground"
        alt_baro = None if ground else _num(alt)
        alt_geom = _num(p[10]) if len(p) > 10 else None
        gs = _num(p[4])
        source = p[9] if len(p) > 9 else None

        bucket = int(ts) // step_s
        if bucket != last_bucket:
            last_bucket = bucket
            points.append((int(ts), icao, lat, lon, alt_baro, alt_geom, ground, nac, ver))

        if ground:
            prev = prev_state = None
            continue
        if prev is not None and 0 < ts - prev[0] <= MAX_GAP_S:
            km = distance_km(prev[1], prev[2], lat, lon)
            if km >= JUMP_MIN_KM:
                kt = km / 1.852 / ((ts - prev[0]) / 3600)
                if kt > JUMP_KT:
                    jumps.append((int(ts), icao, prev[1], prev[2], lat, lon, ts - prev[0], kt, gs, nac, nic, source))
        prev = (ts, lat, lon)

        if nac is None:
            continue
        degraded = nac < DEGRADED_NACP_BELOW
        if prev_state is not None and degraded != prev_state[3] and ts - prev_state[0] <= MAX_GAP_S:
            transitions.append((int(ts), icao, "lost" if degraded else "recovered", lat, lon, alt_baro,
                                int(prev_state[0]), prev_state[1], prev_state[2], prev_state[4], nac))
        prev_state = (ts, lat, lon, degraded, nac)
    return points, transitions, jumps

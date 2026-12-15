"""Compare the statistical and ML detectors honestly.

There is NO ground truth for real jamming events in this data. So we do two things:
  1. Injection test: take a quiet region of the real last day, raise its degraded share to a chosen level
     over clusters of 1, 7 or 19 hexes (simulating a new jammer), and ask whether each detector finds it.
  2. Agreement on real data: how many hex-days each flags, and how much they overlap.

Caveat: injection measures sensitivity to OUR simulated events, which are idealised (uniform and instant).
It says nothing about false alarms on real data: a "false positive" there may be a genuine event.

Usage:  python -m gnssjam.benchmark
"""

import copy
import random

import h3

from gnssjam.config import MIN_AIRCRAFT_PER_HEX
from gnssjam.detect_ml import MLDetector, features
from gnssjam.detect_stat import flag_hex_days, load_hex_days

SEVERITIES = [20, 35, 60]  # % of aircraft degraded inside the injected cluster
SIZES = {1: 0, 7: 1, 19: 2}  # number of hexes -> grid_disk radius
TRIALS = 40


def inject(series, hexes, day, pct):
    s = copy.copy(series)
    for h in hexes:
        s[h] = dict(series[h])
        old_pct, n = s[h][day]
        s[h][day] = (max(old_pct, pct), n)
    return s


def main(rate=None):
    series, pos = load_hex_days()
    days = sorted({d for v in series.values() for d in v})
    day = days[-1]
    ml = MLDetector(**({} if rate is None else {"rate": rate})).fit(series)

    # --- 2. agreement on real data
    rows = [(h, d) for h, v in series.items() for d in v]
    st = {(f["hex"], f["day"]) for f in flag_hex_days(series)}
    mlf = set(ml.flag(series, rows))
    both = st & mlf
    print(f"days: {days[0]}..{days[-1]} ({len(days)})")
    print(f"real data flags: stat={len(st)}  ml={len(mlf)}  both={len(both)}  "
          f"jaccard={len(both) / max(1, len(st | mlf)):.2f}")

    # --- 1. injection on the last day: candidate centres are quiet, well-sampled hexes
    cand = []
    for h, v in series.items():
        if day in v and v[day][1] >= MIN_AIRCRAFT_PER_HEX + 5 and v[day][0] < 3:
            ring = [x for x in h3.grid_disk(h, 2) if x in series and day in series[x]]
            if len(ring) >= 15:
                cand.append(h)
    rng = random.Random(0)
    print(f"{len(cand)} candidate quiet centres; {TRIALS} trials per cell")
    print(f"{'size':>4s} {'sev%':>5s} | {'stat hit':>8s} {'stat frac':>9s} | {'ml hit':>6s} {'ml frac':>8s}")
    results = []
    for size, radius in SIZES.items():
        for sev in SEVERITIES:
            hit = {"stat": 0, "ml": 0}
            frac = {"stat": 0.0, "ml": 0.0}
            for c in rng.sample(cand, min(TRIALS, len(cand))):
                hexes = [x for x in h3.grid_disk(c, radius) if x in series and day in series[x]]
                s2 = inject(series, hexes, day, sev)
                tgt = [(h, day) for h in hexes]
                fs = {(f["hex"], f["day"]) for f in flag_hex_days({h: s2[h] for h in hexes})} & set(tgt)
                # the stat detector only needs each hex's own history; the ML one also needs neighbours
                fm = set(ml.flag(s2, tgt))
                for k, f in (("stat", fs), ("ml", fm)):
                    hit[k] += bool(f)
                    frac[k] += len(f) / len(tgt)
            n = min(TRIALS, len(cand))
            results.append((size, sev, hit["stat"] / n, frac["stat"] / n, hit["ml"] / n, frac["ml"] / n))
            print(f"{size:4d} {sev:5d} | {hit['stat'] / n:8.2f} {frac['stat'] / n:9.2f} | "
                  f"{hit['ml'] / n:6.2f} {frac['ml'] / n:8.2f}")
    return results


if __name__ == "__main__":
    import sys
    main(float(sys.argv[1]) if len(sys.argv) > 1 else None)  # e.g. 0.02 = flag the top 2%

"""Compare the old likelihood method (locate.py) with transition-point NLS (locate_nls.py).

Scenarios, all simulated except the last: single jammer, two jammers, a moving jammer, and calibration of the
90% bootstrap region. Then the real Baltic day. Writes docs/assets/data/localisation.json.
Usage: python scripts/localisation_study.py [n_trials]
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from gnssjam import locate  # noqa: E402
from gnssjam import locate_nls as L

TRIALS = int(sys.argv[1]) if len(sys.argv) > 1 else 12
CENTRE = (54.5, 20.5)
OUT = Path(__file__).resolve().parents[1] / "docs" / "assets" / "data" / "localisation.json"


def old_fit(rep, truth):
    la, lo = truth
    keep = np.random.default_rng(0).choice(len(rep["bad"]), min(len(rep["bad"]), 5000), replace=False)
    r = {k: v[keep] for k, v in rep.items()}
    if r["bad"].sum() < 30:
        return None
    return locate.fit(r, (la - 4, la + 4, lo - 7, lo + 7), coarse=0.5, fine=0.1)


def clean(t):
    """Transitions as the real pipeline would use them: single-report blips removed."""
    k = L.drop_blips(t["icao"], t["ts"], t["kind"])
    return {key: v[k] for key, v in t.items()}


def jam(offset_km, scale=1.0):
    return (CENTRE[0] + offset_km[0] / 111.2, CENTRE[1] + offset_km[1] / (111.2 * np.cos(np.radians(CENTRE[0]))), scale)


def nearest(est, jammers):
    return float(min(L.haversine_km(est["lat"], est["lon"], j[0], j[1]) for j in jammers))


def stats(x):
    x = [v for v in x if v is not None]
    return {"n": len(x), "median_km": round(float(np.median(x)), 1) if x else None,
            "p90_km": round(float(np.quantile(x, 0.9)), 1) if x else None}


def main():
    out = {"trials": TRIALS}
    # 1 single jammer: full strength, and a weak one the full-horizon assumption does not fit
    for name, scale in (("single_strong", 1.0), ("single_weak", 0.55)):
        e_new, e_old, e_new_s = [], [], []
        for s in range(TRIALS):
            j = [jam((0, 0), scale)]
            sim = L.simulate(j, seed=s)
            t = clean(sim["trans"])
            if len(t["lat"]) < 6:
                continue
            f = L.fit_nls(t["lat"], t["lon"], t["alt_m"])
            e_new.append(nearest(f, j))
            fs = L.fit_nls(t["lat"], t["lon"], t["alt_m"], fit_scale=True)
            e_new_s.append(nearest(fs, j))
            o = old_fit(sim["reports"], CENTRE)
            e_old.append(nearest(o, j) if o else None)
        out[name] = {"nls_fixed_scale": stats(e_new), "nls_fitted_scale": stats(e_new_s), "old_likelihood": stats(e_old)}
        print(name, out[name], flush=True)
    # 2 two jammers 400 km apart
    e1, e2, eo, nfound = [], [], [], []
    for s in range(TRIALS):
        j = [jam((0, -180)), jam((0, 180))]
        sim = L.simulate(j, seed=100 + s, n_aircraft=90)
        t = clean(sim["trans"])
        single = L.fit_nls(t["lat"], t["lon"], t["alt_m"])
        e1.append(nearest(single, j))
        multi = L.fit_multi(t["lat"], t["lon"], t["alt_m"], seed=s)
        nfound.append(len(multi))
        if multi:
            e2.append(float(np.mean([nearest(m, j) for m in multi[:2]])))
        o = old_fit(sim["reports"], CENTRE)
        eo.append(nearest(o, j) if o else None)
    out["two_jammers"] = {"nls_single_fit": stats(e1), "nls_multi_fit": stats(e2), "old_likelihood": stats(eo),
                          "jammers_found": {str(k): nfound.count(k) for k in sorted(set(nfound))}}
    print("two", out["two_jammers"], flush=True)
    # 3 moving jammer: 150 km over the run. error is measured to the mean position
    e_new, e_old = [], []
    for s in range(TRIALS):
        j = [jam((0, 0))]
        sim = L.simulate(j, seed=200 + s, drift_km=(0, 150))
        t = clean(sim["trans"])
        f = L.fit_nls(t["lat"], t["lon"], t["alt_m"])
        e_new.append(nearest(f, j))
        o = old_fit(sim["reports"], CENTRE)
        e_old.append(nearest(o, j) if o else None)
    out["moving_150km"] = {"nls": stats(e_new), "old_likelihood": stats(e_old)}
    print("moving", out["moving_150km"], flush=True)
    # 4 calibration of the 90% bootstrap region, single strong jammer, offset truths
    inside, radii = 0, []
    N = max(TRIALS * 2, 20)
    for s in range(N):
        j = [jam((np.random.default_rng(s).uniform(-80, 80), np.random.default_rng(s + 1).uniform(-80, 80)))]
        t = clean(L.simulate(j, seed=300 + s)["trans"])
        b = L.bootstrap_region(t["lat"], t["lon"], t["alt_m"], n_boot=60, seed=s)
        if b is None:
            continue
        radii.append(b["radius_km"])
        inside += nearest(b, j) <= b["radius_km"]
    out["calibration_90"] = {"trials": len(radii), "truth_inside": int(inside), "fraction": round(inside / max(len(radii), 1), 2),
                             "median_radius_km": round(float(np.median(radii)), 1)}
    print("calibration", out["calibration_90"], flush=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

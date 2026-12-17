import numpy as np

from gnssjam import locate_nls as L

TRUTH = (54.5, 20.5)


def test_horizon_matches_formula():
    assert abs(L.horizon_km(10000.0, 0.0) - 412.0) < 1e-6
    assert L.horizon_km(10000.0) > L.horizon_km(5000.0)


def test_recovers_a_single_strong_jammer():
    errs = []
    for seed in range(5):
        la, lo, al, _ = zip(*L.simulate_transitions(TRUTH, seed=seed))
        e = L.fit_nls(la, lo, al)
        errs.append(float(L.haversine_km(e["lat"], e["lon"], *TRUTH)))
    assert np.median(errs) < 15 and max(errs) < 40


def test_exact_circles_give_exact_answer():
    rng = np.random.default_rng(0)
    alt = rng.uniform(8000, 12000, 8)
    ang = rng.uniform(0, 2 * np.pi, 8)
    R = L.horizon_km(alt)
    # points exactly R km from the truth along great circles
    d, p1, l1, b = R / 6371.0, np.radians(TRUTH[0]), np.radians(TRUTH[1]), ang
    p2 = np.arcsin(np.sin(p1) * np.cos(d) + np.cos(p1) * np.sin(d) * np.cos(b))
    l2 = l1 + np.arctan2(np.sin(b) * np.sin(d) * np.cos(p1), np.cos(d) - np.sin(p1) * np.sin(p2))
    la, lo = np.degrees(p2), np.degrees(l2)
    e = L.fit_nls(la, lo, alt, sigma_km=5.0)
    assert L.haversine_km(e["lat"], e["lon"], *TRUTH) < 1.0


def test_weak_jammer_needs_fitted_scale():
    la, lo, al, _ = zip(*L.simulate_transitions(TRUTH, scale=0.5, seed=3))
    fixed = L.fit_nls(la, lo, al)
    free = L.fit_nls(la, lo, al, fit_scale=True)
    assert free["scale"] < 0.7
    assert L.haversine_km(free["lat"], free["lon"], *TRUTH) < L.haversine_km(fixed["lat"], fixed["lon"], *TRUTH) + 1


def test_too_few_points():
    assert L.fit_nls([54.0, 55.0], [20.0, 21.0], [10000, 10000]) is None


def test_drop_blips_removes_single_report_glitches_only():
    icao = np.array([1, 1, 2, 2])
    ts = np.array([0.0, 60.0, 0.0, 3000.0])
    kind = np.array(["lost", "recovered", "lost", "recovered"])
    keep = L.drop_blips(icao, ts, kind)
    assert keep.tolist() == [False, False, True, True]  # aircraft 2 stayed degraded for 50 minutes


def test_bootstrap_region_contains_the_truth_and_is_small():
    sim = L.simulate([(54.5, 20.5, 1.0)], seed=5)["trans"]
    k = L.drop_blips(sim["icao"], sim["ts"], sim["kind"])
    b = L.bootstrap_region(sim["lat"][k], sim["lon"][k], sim["alt_m"][k], n_boot=30)
    assert L.haversine_km(b["lat"], b["lon"], 54.5, 20.5) < 30
    assert 0 < b["radius_km"] < 80


def test_multi_finds_at_least_the_dominant_jammer():
    j = [(54.5, 18.0, 1.0), (54.5, 23.0, 1.0)]
    sim = L.simulate(j, seed=7, n_aircraft=90)["trans"]
    k = L.drop_blips(sim["icao"], sim["ts"], sim["kind"])
    found = L.fit_multi(sim["lat"][k], sim["lon"][k], sim["alt_m"][k])
    assert found
    best = min(float(L.haversine_km(f["lat"], f["lon"], a, b)) for f in found for a, b, _ in j)
    assert best < 120

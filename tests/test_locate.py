import numpy as np

from gnssjam import locate


def test_fit_recovers_simulated_jammer():
    rng = np.random.default_rng(0)
    n = 1500
    lat, lon = rng.uniform(52, 56, n), rng.uniform(12, 18, n)
    alt = rng.uniform(3000, 11000, n)
    icao = np.array([f"a{i % 150}" for i in range(n)])
    t_lat, t_lon, k = 54.0, 15.0, 3.5
    d = locate._dist_km(lat, lon, t_lat, t_lon)
    p = locate.EPS + (locate.PMAX - locate.EPS) / (1 + np.exp(-(k * np.sqrt(alt) - d) / locate.SOFT_KM))
    rep = {"lat": lat, "lon": lon, "alt_m": alt, "bad": (rng.random(n) < p).astype(int), "icao": icao}
    est = locate.fit(rep, (52.5, 55.5, 12.5, 17.5), coarse=0.5)
    err = locate._dist_km(est["lat"], est["lon"], t_lat, t_lon)
    assert err < 30
    assert est["radius_km"] > 0

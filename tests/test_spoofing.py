"""Spoofing checks on synthetic tracks with known answers."""

import math

import numpy as np

from gnssjam import spoofing as sp


def straight(n=20, lat0=50.0, lon0=10.0, kt=450.0, step_s=60):
    """An aircraft flying due east at a steady speed."""
    ts = np.arange(n) * step_s
    km_per_step = kt * 1.852 * step_s / 3600
    lon = lon0 + np.arange(n) * km_per_step / (111.32 * math.cos(math.radians(lat0)))
    return ts, np.full(n, lat0), lon


def test_normal_track_is_not_flagged():
    ts, lat, lon = straight()
    assert not sp.check_jumps(ts, lat, lon, gs_kt=np.full(20, 450.0)).fired


def test_teleport_is_flagged():
    ts, lat, lon = straight()
    lat, lon = lat.copy(), lon.copy()
    lat[10:] += 2.0  # 222 km north in one minute
    e = sp.check_jumps(ts, lat, lon)
    assert e.fired and e.values["index"] == 10 and e.values["worst_kt"] > 1000


def test_network_computed_positions_are_ignored():
    ts, lat, lon = straight()
    lat = lat.copy()
    lat[10:] += 2.0
    assert not sp.check_jumps(ts, lat, lon, source=["mlat"] * 20).fired
    assert sp.check_jumps(ts, lat, lon, source=["adsb_icao"] * 20).fired


def test_speed_inconsistent_with_reported_ground_speed():
    ts, lat, lon = straight(kt=900.0)  # moves 900 kt, which is under the hard limit
    assert not sp.check_jumps(ts, lat, lon).fired
    assert sp.check_jumps(ts, lat, lon, gs_kt=np.full(20, 450.0)).fired  # but says it is doing 450


def test_short_hops_and_long_gaps_do_not_count():
    ts, lat, lon = straight()
    assert not sp.check_jumps(ts[:2], lat[:2] + 0.05, lon[:2]).fired  # 5 km: below the minimum
    ts2 = ts.copy()
    ts2[10:] += 3000  # a 50-minute gap, not consecutive
    lat2 = lat.copy()
    lat2[10:] += 2.0
    assert not sp.check_jumps(ts2, lat2, lon).fired


def test_altitude_divergence_uses_neighbours_so_weather_cancels():
    peers = [200, 210, 190, 205, 195, 200]
    assert not sp.check_altitude(205, peers).fired
    low_pressure = [p + 900 for p in peers]  # everyone's barometric altitude is off together
    assert not sp.check_altitude(1100, low_pressure).fired
    assert sp.check_altitude(2600, peers).fired  # only this aircraft disagrees


def test_altitude_needs_enough_neighbours():
    e = sp.check_altitude(5000, [100, 100])
    assert not e.fired and "not enough" in e.detail


def test_cluster_of_identical_positions():
    lat = np.r_[np.full(6, 30.0) + np.random.default_rng(0).normal(0, 0.001, 6), 40, 41, 42]
    lon = np.r_[np.full(6, 35.0) + np.random.default_rng(1).normal(0, 0.001, 6), 10, 20, 30]
    clusters = sp.check_clusters(lat, lon)
    assert len(clusters) == 1 and sorted(clusters[0]) == list(range(6))
    assert sp.check_clusters(lat[6:], lon[6:]) == []


def test_ring_of_false_positions():
    ang = np.radians(np.linspace(0, 330, 12))
    r_km = 40.0
    lat = 30.0 + r_km * np.sin(ang) / 111.32
    lon = 35.0 + r_km * np.cos(ang) / (111.32 * math.cos(math.radians(30)))
    e = sp.check_ring(lat, lon)
    assert e.fired and abs(e.values["radius_km"] - r_km) < 1
    rng = np.random.default_rng(2)
    assert not sp.check_ring(30 + rng.uniform(-0.3, 0.3, 12), 35 + rng.uniform(-0.3, 0.3, 12)).fired


def test_half_a_ring_is_not_enough():
    ang = np.radians(np.linspace(0, 90, 12))
    lat = 30.0 + 40 * np.sin(ang) / 111.32
    lon = 35.0 + 40 * np.cos(ang) / (111.32 * math.cos(math.radians(30)))
    assert not sp.check_ring(lat, lon).fired


def test_confident_but_wrong_needs_good_nacp():
    jump = sp.Evidence(True, "jump")
    assert sp.confident_but_wrong({"jump": jump}, nac_p=10)
    assert not sp.confident_but_wrong({"jump": jump}, nac_p=0)  # an aircraft that admits it is lost is not "confident"
    assert not sp.confident_but_wrong({"jump": sp.Evidence(False)}, nac_p=10)


def test_assess_combines_reasons():
    quiet = sp.assess(jumps=sp.Evidence(False), nac_p=10)
    assert not quiet["suspected"] and quiet["reasons"] == []
    bad = sp.assess(jumps=sp.Evidence(True, "1 jump(s)"), cluster=True, nac_p=10)
    assert bad["suspected"] and bad["confident_but_wrong"] and bad["n_checks"] == 2
    assert any("confident but wrong" in r for r in bad["reasons"])
    jammed = sp.assess(jumps=sp.Evidence(True, "1 jump(s)"), nac_p=0)
    assert jammed["suspected"] and not jammed["confident_but_wrong"]


def test_jump_over_3000_km_is_not_counted():
    ts, lat, lon = straight()
    lat = lat.copy()
    lat[10:] += 40.0  # 4,400 km: two aircraft with one address
    assert not sp.check_jumps(ts, lat, lon).fired

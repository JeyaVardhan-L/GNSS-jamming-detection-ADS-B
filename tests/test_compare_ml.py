from datetime import date, timedelta

import h3
import numpy as np

from gnssjam import compare_ml


def test_describe_counts_usually_degraded_and_low_level():
    X = np.array([[50.0, 40.0, 0, np.log1p(10), 0], [5.0, 1.0, 0, np.log1p(20), 0], [60.0, 5.0, 0, np.log1p(30), 0]])
    d = compare_ml.describe(X)
    assert d["count"] == 3 and d["median_aircraft"] == 20
    assert d["share_below_10_pct"] == 0.333 and d["share_usually_degraded"] == 0.667
    assert compare_ml.describe(np.empty((0, 5))) == {"count": 0}


def test_matched_volume_on_synthetic_series():
    rng = np.random.default_rng(0)
    cells = sorted(h3.grid_disk(h3.latlng_to_cell(55, 20, 4), 4))
    days = [date(2025, 6, 1) + timedelta(i) for i in range(8)]
    series = {c: {d: (float(rng.uniform(0, 3)), 20) for d in days} for c in cells}
    for c in cells[:5]:
        series[c][days[-1]] = (60.0, 20)
    out = compare_ml.compare(series, seeds=(0, 1))
    assert out["alerts_each"] == 5
    assert out["both"]["count"] + out["statistics_only"]["count"] == 5
    assert out["both"]["count"] + out["forest_only"]["count"] == 5
    assert out["shared"] >= 3

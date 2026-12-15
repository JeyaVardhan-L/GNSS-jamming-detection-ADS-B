"""Event detection, ML version: Isolation Forest on per-hex-day features.

Isolation Forest is unsupervised: it learns what a "normal" hex-day looks like and scores how easy a
row is to isolate with random splits (anomalies are isolated quickly). We feed it features that
describe a hex-day relative to its own past and its neighbours:

    pct          % of aircraft degraded today
    delta        pct minus the hex's median over the previous WINDOW days
    past_mad     how variable that hex normally is
    log_n        log(1 + aircraft count), a confidence proxy
    nb_mean      mean % degraded of the neighbouring hexes today (real jamming is spatially smooth)

Two choices matter and both are ours, not the model's:
  * the alert threshold: unsupervised models only give a score, so we flag the top RATE of rows;
  * a direction gate: only days WORSE than the hex's median count (the model alone would also
    flag unusually good days).

Usage:  python -m gnssjam.detect_ml
"""

from datetime import timedelta

import h3
import numpy as np
from sklearn.ensemble import IsolationForest

from gnssjam.config import MIN_AIRCRAFT_PER_HEX
from gnssjam.detect_stat import MIN_HISTORY, WINDOW, load_hex_days

FEATURES = ["pct", "delta", "past_mad", "log_n", "nb_mean"]
RATE = 0.003  # flag the top 0.3% of hex-days (similar volume to the statistical detector)


def features(series, rows):
    """Feature matrix for (hex, day) rows. Rows without enough history are dropped.

    Returns (kept_rows, X)."""
    kept, X = [], []
    for h, d in rows:
        pct, n = series[h][d]
        if n < MIN_AIRCRAFT_PER_HEX:
            continue
        past = [series[h][d - timedelta(k)][0] for k in range(1, WINDOW + 1)
                if (d - timedelta(k)) in series[h] and series[h][d - timedelta(k)][1] >= MIN_AIRCRAFT_PER_HEX]
        if len(past) < MIN_HISTORY:
            continue
        med = float(np.median(past))
        mad = float(np.median(np.abs(np.array(past) - med)))
        nbs = [series[nb][d][0] for nb in h3.grid_ring(h, 1)
               if nb in series and d in series[nb] and series[nb][d][1] >= MIN_AIRCRAFT_PER_HEX]
        kept.append((h, d))
        X.append([pct, pct - med, 1.4826 * mad, np.log1p(n), float(np.mean(nbs)) if nbs else pct])
    return kept, np.array(X)


class MLDetector:
    def __init__(self, rate=RATE, seed=0):
        self.model = IsolationForest(n_estimators=200, random_state=seed)
        self.rate = rate

    def fit(self, series):
        rows = [(h, d) for h, days in series.items() for d in days]
        _, X = features(series, rows)
        self.model.fit(X)
        scores = -self.model.score_samples(X)  # higher = more anomalous
        self.threshold = float(np.quantile(scores, 1 - self.rate))
        return self

    def flag(self, series, rows):
        """Return the subset of rows judged anomalous AND worse than the hex's own median."""
        kept, X = features(series, rows)
        if not len(kept):
            return []
        scores = -self.model.score_samples(X)
        return [r for r, s, x in zip(kept, scores, X) if s >= self.threshold and x[1] > 0]


if __name__ == "__main__":
    series, pos = load_hex_days()
    det = MLDetector().fit(series)
    days = sorted({d for v in series.values() for d in v})
    flags = det.flag(series, [(h, d) for h, v in series.items() for d in v])
    print(f"threshold={det.threshold:.3f}; {len(flags)} flagged hex-days over {len(days)} days")

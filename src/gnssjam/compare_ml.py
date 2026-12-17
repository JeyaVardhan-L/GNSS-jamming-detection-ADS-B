"""What does the Isolation Forest flag instead of the statistical detector?

benchmark.py says how often the two agree. This looks at the disagreement: for hex-days flagged by
both, only by the statistics, and only by the forest (at the same number of alerts), what do they
look like? It also checks how much the forest's answer changes with its random seed.

The forest is a baseline for comparison only; label metrics for it, the statistics and a plain red-threshold rule
are in the output (4 dated Gulf labels, 3 controls).

Usage:  python -m gnssjam.compare_ml       (writes docs/assets/data/compare_ml.json)
"""

import json

import numpy as np

from gnssjam import label_metrics
from gnssjam.config import DOCS_DIR
from gnssjam.detect_ml import MLDetector, features
from gnssjam.detect_stat import MIN_PCT, flag_hex_days, load_hex_days


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 1.0


def describe(X) -> dict:
    """Typical values of a group of hex-days. Columns follow detect_ml.FEATURES."""
    if not len(X):
        return {"count": 0}
    pct, delta, mad, log_n, nb = X.T
    return {
        "count": int(len(X)),
        "median_pct_degraded": round(float(np.median(pct)), 1),
        "median_points_above_own_normal": round(float(np.median(delta)), 1),
        "median_aircraft": int(round(float(np.median(np.expm1(log_n))))),
        "median_neighbour_pct": round(float(np.median(nb)), 1),
        "share_usually_degraded": round(float(np.mean(pct - delta >= MIN_PCT)), 3),
        "share_below_10_pct": round(float(np.mean(pct < MIN_PCT)), 3),
    }


def matched_flags(series, rows, n_target, seed=0):
    """Forest flags with the alert rate set so that the count is as close as possible to n_target."""
    det = MLDetector(seed=seed).fit(series)
    kept, X = features(series, rows)
    scores = -det.model.score_samples(X)
    worse = X[:, 1] > 0
    order = np.argsort(-scores[worse])[:n_target]
    idx = np.flatnonzero(worse)[order]
    return {kept[i] for i in idx}, kept, X


def compare(series, seeds=(0, 1, 2)):
    rows = [(h, d) for h, v in series.items() for d in v]
    stat = {(f["hex"], f["day"]) for f in flag_hex_days(series)}
    ml, kept, X = matched_flags(series, rows, len(stat), seeds[0])
    at = {r: i for i, r in enumerate(kept)}

    def group(keys):
        return describe(X[[at[k] for k in keys if k in at]])

    other = [matched_flags(series, rows, len(stat), s)[0] for s in seeds[1:]]

    days = label_metrics.window_days()

    def lab(flags):
        r = label_metrics.score(flags, series, days)
        return {"alerts": len(set(flags)), "recall": r["recall"], "n_scored": r["n_scored"],
                "control_false_alarm_rate": r["control_false_alarm_rate"], "control_flagged": r["control_flagged"]}

    labels_out = {"statistics": lab(stat), "forest_same_alert_count": lab(ml), "red_threshold_baseline": lab(label_metrics.naive_flags(series)),
                  "forest_default_rate": lab(set(MLDetector(seed=seeds[0]).fit(series).flag(series, rows)))}
    return {"label_metrics": labels_out,
        "alerts_each": len(stat),
        "shared": len(stat & ml),
        "jaccard": round(jaccard(stat, ml), 3),
        "both": group(stat & ml),
        "statistics_only": group(stat - ml),
        "forest_only": group(ml - stat),
        "forest_seed_overlap": [round(jaccard(ml, o), 3) for o in other],
    }


def main():
    series, _ = load_hex_days()
    out = compare(series)
    path = DOCS_DIR / "assets" / "data" / "compare_ml.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

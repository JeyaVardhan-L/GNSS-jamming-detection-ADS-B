# Statistical vs ML event detection

Data: 8 days (12-19 June 2025), noise-filtered H3 res-4 hex-days. There is **no ground truth** for real
jamming events, so the comparison uses simulated events plus agreement on real data. Reproduce with
`python -m gnssjam.benchmark 0.003` and `python -m gnssjam.benchmark 0.02`.

## The two detectors
- **Statistical** (`detect_stat.py`): robust z-score against the hex's own previous 7 days, plus level and
  jump gates. Parameters: z >= 4, >= 10%, >= 10 points above median, >= 5 aircraft.
- **ML** (`detect_ml.py`): Isolation Forest on [pct, delta vs own median, own variability, log aircraft count,
  neighbour mean]. Alert threshold = top `rate` of scores; only days worse than the hex's median count.

## Injection test (last day, 40 random quiet locations per cell)
A cluster of hexes is raised to a given % degraded. "Hit" = at least one injected hex flagged;
"frac" = share of injected hexes flagged.

| Cluster | Severity | Stat hit / frac | ML (top 0.3%) hit / frac | ML (top 2%) hit / frac |
|---|---|---|---|---|
| 1 hex | 20% | 1.00 / 1.00 | 0.00 / 0.00 | 0.03 / 0.03 |
| 1 hex | 35% | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 / 1.00 |
| 1 hex | 60% | 0.97 / 0.97 | 0.00 / 0.00 | 0.97 / 0.97 |
| 7 hexes | 20% | 1.00 / 0.88 | 0.00 / 0.00 | 0.97 / 0.57 |
| 7 hexes | 35% | 1.00 / 0.92 | 0.00 / 0.00 | 1.00 / 0.93 |
| 7 hexes | 60% | 1.00 / 0.96 | 1.00 / 0.29 | 1.00 / 0.96 |
| 19 hexes | 20% | 1.00 / 0.84 | 0.00 / 0.00 | 1.00 / 0.63 |
| 19 hexes | 35% | 1.00 / 0.90 | 0.00 / 0.00 | 1.00 / 0.90 |
| 19 hexes | 60% | 1.00 / 0.89 | 1.00 / 0.58 | 1.00 / 0.89 |

## Agreement on real data
| | Flagged hex-days | Overlap with the other |
|---|---|---|
| Statistical | 647 | |
| ML, top 0.3% | 165 | 20 both (Jaccard 0.03) |
| ML, top 2% | 871 | 235 both (Jaccard 0.18) |

## Honest reading
- At a similar alert volume (about 650 vs 870 flags) the ML model **matches** the statistical baseline on
  simulated events; it does **not beat** it. It also needs a much looser threshold to get there: at the
  strict 0.3% cut it misses almost every moderate event, because an Isolation Forest ranks by rarity and
  a 20-35% jump is not rare compared with the extreme 100%-bad hexes.
- The two agree on only 18% of flags (best case). That means most flags are not shared; with no ground
  truth I cannot say which side is right. Flags found by **both** (235) are the most trustworthy subset.
- The statistical detector is simpler, has meaningful units (points above normal) and gets 1-hex events;
  the ML one uses neighbours but gains nothing measurable here. Recommendation: statistical detector
  as the primary, ML as a second opinion ("confirmed by both").
- Simulated events are idealised (instant, uniform, all aircraft), so these hit rates are an upper bound.
- Only 8 days of history. Short baselines are the biggest weakness of both approaches; a month or more
  would help the ML model more than the simple statistic.

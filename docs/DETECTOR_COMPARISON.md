# Statistical vs ML event detection

Data: 11 days (12-22 June 2025, UTC), noise-filtered H3 res-4 hex-days. There is **no ground truth** for real
jamming events yet, so the comparison uses simulated events plus agreement on real data. Reproduce with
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
| 1 hex | 20% | 0.97 / 0.97 | 0.00 / 0.00 | 0.00 / 0.00 |
| 1 hex | 35% | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 / 1.00 |
| 1 hex | 60% | 1.00 / 1.00 | 0.00 / 0.00 | 1.00 / 1.00 |
| 7 hexes | 20% | 1.00 / 0.97 | 0.00 / 0.00 | 0.62 / 0.18 |
| 7 hexes | 35% | 1.00 / 0.98 | 0.00 / 0.00 | 1.00 / 0.98 |
| 7 hexes | 60% | 1.00 / 0.98 | 0.42 / 0.07 | 1.00 / 0.98 |
| 19 hexes | 20% | 1.00 / 0.95 | 0.00 / 0.00 | 1.00 / 0.32 |
| 19 hexes | 35% | 1.00 / 0.95 | 0.00 / 0.00 | 1.00 / 0.96 |
| 19 hexes | 60% | 1.00 / 0.96 | 0.55 / 0.16 | 1.00 / 0.96 |

## Agreement on real data
| | Flagged hex-days | Also flagged by the statistical detector |
|---|---|---|
| Statistical | 940 | |
| ML, top 0.3% | 298 | 29 (Jaccard 0.02) |
| ML, top 2% | 1,511 | 256 (Jaccard 0.12) |

## What the forest flags instead
Both detectors set to raise the same number of alerts (940), from `python -m gnssjam.compare_ml`. They share 132.

| Median of the group | Both (132) | Statistics only (808) | Forest only (808) |
|---|---|---|---|
| Degraded aircraft | 45% | 17% | 45% |
| Points above the hex's own normal | 28 | 15 | 13 |
| Aircraft in the hex | 11 | 8 | 14 |
| Neighbouring hexes degraded | 32% | 6% | 35% |
| Hex is normally degraded (10% or more) | 63% | 5% | 92% |

The forest mostly picks places that are **already bad every day** and have bad neighbours. Those are unusual
compared with the whole world, which is what an Isolation Forest measures, but they are not new. The question
this project asks is "what changed here", and 92% of the forest's own alerts are in hexes that were degraded
before. The statistics pick up smaller, newer rises in normally quiet places, some of which will be chance in
hexes with only 8 aircraft. The forest is fairly stable between random seeds (overlap about 0.90), so this is
not bad luck with one model.

## Reading
- The ML model does **not beat** the statistical detector. At the strict 0.3% cut it misses almost every
  moderate event, because an Isolation Forest ranks by rarity and a 20-35% jump is not rare next to the
  hexes where every aircraft is degraded.
- At the 2% cut it raises about 60% more flags (1,511 against 940) and still misses most single 20% hexes.
- The two mostly flag different hex-days. Without ground truth I cannot say which side is right. Flags found
  by both are the safer subset.
- The statistical detector is simpler and its number means something (points above normal), so it stays the
  primary. The ML model is kept as a comparison only.
- Simulated events are idealised (instant, uniform, all aircraft), so these hit rates are an upper bound.
- Only 11 days of history. A longer baseline may change this result, and it has not been tested yet.

## Against labels
Recall (4 dated Gulf labels) and control false alarm rates for the statistical detector, the forest and a plain red threshold are in `docs/VALIDATION.md`. All three find all four labels; they differ in false alarms (0.046%, 0.026% at equal alert count, and 0.69%).

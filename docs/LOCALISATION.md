# Localisation: old likelihood method against transition-point least squares

Code: `src/gnssjam/locate.py` (old), `src/gnssjam/locate_nls.py` (new), `scripts/localisation_study.py`,
`scripts/localise_real.py`. Numbers: `docs/assets/data/localisation.json`. What each method assumes is in the
module docstrings; the literature is in `docs/LOCALISATION_LITERATURE.md`.

**Old method.** Fits every airborne report by a likelihood: the chance a report is degraded falls with distance relative to `k * sqrt(altitude)`.
Grid search over position and k.
**New method.** Takes only the points where an aircraft loses or regains integrity, after dropping loss-and-recovery
pairs under 4 minutes (single-report glitches). Each point puts the jammer on a circle of one radio-horizon radius.
Robust non-linear least squares finds the point closest to all circles. With `fit_scale` the horizon is allowed to
shrink to a fraction `s` (a weak jammer). Several jammers: intersections of random circle pairs are clustered with DBSCAN
(40 km), each dense cluster is refitted on the transitions that agree with it, and those are removed.
The uncertainty region is a bootstrap (resample transitions, refit) with a circle holding 90% of the refits.

## Simulation (12 trials per row, median error in km, 90th percentile in brackets)
Simulated straight flights at 25,000 to 40,000 ft past the jammer(s) with 8 km position noise, 5% noise on the horizon and 2% random bad reports.
These are our own generative assumptions, which favour the new method on the strong-jammer row (it assumes the same horizon law the simulation uses).

| Scenario | Old likelihood | New, horizon fixed at 1 | New, horizon scale fitted |
|---|---|---|---|
| One strong jammer (full horizon) | 45.5 (59.2) | 5.9 (10.7) | 6.2 (9.8) |
| One weak jammer (55% of horizon) | 8.8 (12.9) | 313.2 (370.4) | 7.9 (11.8) |
| Jammer moving 150 km during the run | 29.9 (38.1) | 13.0 (19.0) | not run |
| Two jammers 360 km apart | 167.2 (179.6) | 125.8 (176.2) single fit; **78.2 (95.1)** with the multi-jammer fit | not run |

- **Weak jammer.** With the horizon fixed at 1 the new method is wrong by hundreds of kilometres. It only works when the scale is fitted.
  The assumption "strong jammer" fails silently otherwise, and the residuals (`rms_km`) are the only warning.
- **Old method on strong jammers.** Its model has a coarse grid of strengths (k of 3.5 and 5 around a true 4.12) and a smooth edge. Part of its
  45 km error is that mismatch. Under a weak jammer it does well, because its strength parameter can absorb the weakness.
- **Two jammers fail.** The multi-jammer fit found 2 jammers in 1 of 12 trials, 3 in 9 and 4 in 2. The extra ones are false. Its error, the mean
  distance from each of its two largest clusters to the nearest true jammer, is 78 km. That is better than the single fits but not good.
- **Moving jammer.** Measured against the mean position. Both methods sit between the start and the end; neither tracks motion.

## Calibration of the 90% region
24 simulated single strong jammers at random offsets; the truth was inside the 90% bootstrap circle in **22 of 24 (92%)**; median radius 9.9 km.
24 trials cannot tell 80% from 100%, and the simulation generates data from the same model the fit assumes, so this is the best case.
In `locate.py` the old region held the truth in only 6 of 10 trials when the data departed from its model.

## Real data: 12 June 2025, Baltic box (52 to 60 N, 12 to 32 E), flights above 15,000 ft
2,769 transitions, 949 after dropping glitches, from 484 aircraft. The jammers are unknown, so nothing below is an error.

| Method | Result |
|---|---|
| New, one jammer | (55.21 N, 22.93 E), but the fit's rms residual is **154 km**, which says one circle-centre does not explain the data. 90% radius 31 km is not trustworthy |
| New, several jammers | two clusters: (55.51 N, 19.54 E) with 133 transitions (rms 19 km) and (55.96 N, 19.19 E) with 80 (rms 9.5 km). Both are in the open sea north-west of Kaliningrad, about 40 km apart |
| Old likelihood, first run | (53.2 N, 29.1 E), radius 39 km: **459 km** from the new single-jammer estimate |
| Old likelihood, second run | (54.8 N, 19.7 E), radius 31 km: 211 km from the single-jammer estimate and about 90 km from the first multi-jammer estimate |

**The old method is not repeatable here.** The two runs use the same day and settings. The only difference is which 8,000 of the
reports the random subsample picks, because the database does not return rows in a fixed order. Two answers 1,000 km apart show the
likelihood surface has several peaks over this region, and the 95% radius of 31 to 39 km is not a safe error bar. The transition
method uses all its points and is deterministic for a given seed. The second run is saved in `docs/assets/data/localisation_real.json`.

Old and new disagreed by 459 km in one run and 211 km in the next, and a 154 km residual shows the single-jammer model fails here. We have no
independent site to check against. The sources read for this project describe the Baltic by region and period, not by
transmitter. The new multi-jammer estimates are what the transition geometry gives under a strong-jammer assumption; they are
**not** a confirmed or even a probable location, and both could come from a different mechanism (for example several weaker sources, or a source whose
power varies in time). Not run: the Kaliningrad estimate on other days, and a check against the 5 November 2025 transitions.

## What was not tested
- Terrain, antenna patterns, jammer power changing during a run, and aircraft altitude errors.
- Moving jammers other than a straight drift; the multi-jammer fit with more than two sources.
- Any comparison with the Stanford power-model NLLS, which was not re-implemented.

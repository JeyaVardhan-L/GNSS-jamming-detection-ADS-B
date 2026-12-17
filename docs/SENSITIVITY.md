# Threshold sensitivity

How much do the results depend on numbers I picked by hand? Reproduce with `python -m gnssjam.sensitivity`
(11 days, 12-22 June 2025). Plot: [img/sensitivity.png](img/sensitivity.png). Raw numbers:
`docs/assets/data/sensitivity.json`.

**This measures stability, not accuracy.** There are no incident labels yet, so no recall or false alarm rate
can be given. Those are added after the labelled incident list exists.

## What it shows
- **The NACp cutoff matters most.** Moving it from 8 to 9 multiplies red hex-days by about 12 (10,282 to
  120,228) and only 30 of every 100 combined hotspots stay the same. NACp 8 is a common, healthy value, so a
  cutoff of 9 counts normal aircraft as degraded. Going down to 7 is milder (7,625 red, overlap 0.77).
- **The minimum aircraft count matters a lot.** At 3 aircraft there are 84 events, at 20 there are 10. A high
  minimum throws away thinly flown areas, which is why the hotspot overlap falls to 0.18.
- **The z cutoff changes how many alerts there are, not the map.** Flagged hex-days go from 1,515 at z 3 to
  490 at z 5.
- **The share of bad reports per aircraft is mild**, and **the baseline length barely matters** here. With only
  11 days, baselines of 10 and 14 days cannot differ, so this does not show that long baselines are unimportant.
- **By region**, flagged counts in the Baltic, Eastern Mediterranean, Black Sea and Hormuz stay in the same range
  for NACp 7 to 9. Delhi has no flagged hex-day at any of these settings. Amritsar / Jammu has no data at all.

The defaults are kept. They are not shown to be correct, only to be on the stable side of the NACp 9 jump.

<!-- generated: tables -->

### NACp cutoff

| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |
|---|---|---|---|---|
| 6 | 467 | 29 | 6,808 | 0.69 |
| 7 | 552 | 35 | 7,625 | 0.77 |
| 8 (default) | 940 | 56 | 10,282 | 1.00 |
| 9 | 3,482 | 211 | 120,228 | 0.30 |
| 10 | 2,031 | 106 | 227,982 | 0.09 |

### share of reports

| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |
|---|---|---|---|---|
| 0.3 | 1,015 | 64 | 11,440 | 0.87 |
| 0.4 | 946 | 61 | 10,566 | 0.96 |
| 0.5 (default) | 940 | 56 | 10,282 | 1.00 |
| 0.6 | 858 | 49 | 8,989 | 0.82 |
| 0.7 | 819 | 45 | 8,367 | 0.75 |

### min aircraft

| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |
|---|---|---|---|---|
| 3 | 1,400 | 84 | 11,810 | 0.46 |
| 5 (default) | 940 | 56 | 10,282 | 1.00 |
| 8 | 508 | 19 | 8,429 | 0.49 |
| 12 | 317 | 17 | 6,780 | 0.33 |
| 20 | 180 | 10 | 5,235 | 0.18 |

### z cutoff

| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |
|---|---|---|---|---|
| 2.5 | 1,647 | 116 | 10,282 | 1.00 |
| 3.0 | 1,515 | 109 | 10,282 | 1.00 |
| 4.0 (default) | 940 | 56 | 10,282 | 1.00 |
| 5.0 | 490 | 20 | 10,282 | 1.00 |
| 6.0 | 280 | 9 | 10,282 | 1.00 |

### baseline days

| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |
|---|---|---|---|---|
| 3 | 881 | 59 | 10,282 | 1.00 |
| 5 | 955 | 59 | 10,282 | 1.00 |
| 7 (default) | 940 | 56 | 10,282 | 1.00 |
| 10 | 925 | 52 | 10,282 | 1.00 |
| 14 | 925 | 52 | 10,282 | 1.00 |

### Joint grid (NACp cutoff x z cutoff)

| NACp | z | Flagged | Events | Red | Overlap |
|---|---|---|---|---|---|
| 7 | 3.0 | 874 | 60 | 7,625 | 0.77 |
| 7 | 4.0 | 552 | 35 | 7,625 | 0.77 |
| 7 | 5.0 | 299 | 16 | 7,625 | 0.77 |
| 8 | 3.0 | 1,515 | 109 | 10,282 | 1.00 |
| 8 | 4.0 | 940 | 56 | 10,282 | 1.00 |
| 8 | 5.0 | 490 | 20 | 10,282 | 1.00 |
| 9 | 3.0 | 5,483 | 390 | 120,228 | 0.30 |
| 9 | 4.0 | 3,482 | 211 | 120,228 | 0.30 |
| 9 | 5.0 | 2,100 | 105 | 120,228 | 0.30 |

### By region at the default NACp cutoff and its neighbours (flagged hex-days / hotspot overlap)

| Region | NACp 7 | NACp 8 | NACp 9 | z 3 | z 5 |
|---|---|---|---|---|---|
| Amritsar / Jammu | 0 / 1.00 | 0 / 1.00 | 0 / 1.00 | 0 / 1.00 | 0 / 1.00 |
| Delhi IGI | 0 / 1.00 | 0 / 1.00 | 0 / 0.00 | 0 / 1.00 | 0 / 1.00 |
| Baltic | 42 / 0.82 | 36 / 1.00 | 45 / 0.60 | 57 / 1.00 | 23 / 1.00 |
| Eastern Mediterranean | 25 / 0.74 | 29 / 1.00 | 20 / 0.38 | 36 / 1.00 | 16 / 1.00 |
| Black Sea | 11 / 1.00 | 11 / 1.00 | 11 / 1.00 | 23 / 1.00 | 2 / 1.00 |
| Strait of Hormuz | 29 / 0.82 | 32 / 1.00 | 45 / 0.54 | 43 / 1.00 | 21 / 1.00 |

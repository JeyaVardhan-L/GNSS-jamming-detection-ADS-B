# Case studies

Code: `src/gnssjam/case_studies.py`. Output: `docs/assets/data/case_studies.json`. Guide chapters 13 to 16.
Data: the 11 days 12 to 22 June 2025 plus 5 November 2025 (a single day with no 7-day baseline and no faulty-transponder
filter). The long backfill has not been run, so there is nothing older. Boxes are ours and are drawn only to summarise.

For each box and day the output has the aircraft-weighted share of degraded aircraft over judged hexagons (5 or more aircraft),
the red hexagons, coverage (no coverage, too few, judged), suspected-spoofing hexagons, the events that touch the box, and a
transition-point localisation for the two days that have full-resolution transitions (12 June and 5 November). The contiguous US,
Iberia and France, and Germany are computed the same way as controls.

| Case study | Box | Degraded share 12 to 22 June | Events | Reading |
|---|---|---|---|---|
| Baltic | 54 to 60 N, 17 to 28 E | 12% to 21% every day | 3 (15 to 17 June) | Persistent, so the new-event detector stays quiet. 84 suspected spoofing hexagon-days, around Kaliningrad. |
| Strait of Hormuz | 24 to 28 N, 54 to 58 E | 2.5% (12 to 15 June) to 10.6% (18 to 22 June) | 1 (16 to 21 June, 17 hexagons) | Agrees in date and place with UKMTO and JMIC advisories, which lean partly on ADS-B maps. |
| Eastern Mediterranean | 31 to 36 N, 30 to 36 E | 3% to 10% | 2 (17 to 21 June) | General source only (EASA). 39 suspected spoofing hexagon-days off Lebanon. |
| Black Sea | 41 to 46 N, 29 to 41 E | 28% to 35% (judged part only, about a fifth of the box) | 2 (20 to 22 June) | Highest steady level. EASA names the region, no dated event. The localisation cluster near the Turkish coast may reflect the routes. |
| India: Delhi | 27.8 to 29.4 N, 76.3 to 77.9 E | 2.1% in June, 2.7% on 5 Nov 2025 | 0 | Partly covered. No clear rise on one November day. 8 aircraft with jumps on 5 Nov against 0 on 12 June is a lead, not a result. |
| India: Amritsar / Jammu | 31 to 33.5 N, 73.8 to 75.8 E | not judged | 0 | No aircraft reports at all. Cannot confirm or refute the Indian reports. |

Localisation estimates for every box are estimates under a strong-jammer assumption and have no ground truth. Several come out as
several clusters close together, which can mean several jammers, one weaker one, or an artefact of the aircraft routes.

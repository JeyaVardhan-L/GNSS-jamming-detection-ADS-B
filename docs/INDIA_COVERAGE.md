# Can this data see India at all?

Measured before any India analysis, with `python -m gnssjam.region_coverage` on the adsb.lol archive.
Numbers: `docs/assets/data/region_coverage.json`. The boxes are ours, drawn only for this check.

| Box | Day | Hexes with no aircraft | Too few aircraft | Enough to judge | Reports |
|---|---|---|---|---|---|
| Amritsar / Jammu | 2025-06-15 | 100% | 0% | 0% | 0 |
| Amritsar / Jammu | 2025-11-05 | 100% | 0% | 0% | 0 |
| Delhi IGI | 2025-06-15 | 14.3% | 21.4% | 64.3% | 7,194 |
| Delhi IGI | 2025-11-05 | 7.1% | 7.1% | 85.7% | 11,714 |
| Germany (comparison) | 2025-11-05 | 0% | 0% | 100% | 263,601 |

**Amritsar and Jammu are invisible to this data.** On both checked days (2025-06-15 and 2025-11-05) there is
not a single NACp report within 200 km of either city. adsb.lol depends on volunteer receivers and there is
evidently none in range. This project therefore cannot confirm, refute or measure the interference reported there,
and no map here may show the area as clean. Only two days were checked for this statement; the backfill
includes one block in March 2024 to see whether coverage was ever different.

**Delhi is partly visible**, mostly within about 75 km of the airport. A comparison between the reported
period (November 2025) and other periods is possible for Delhi, and only there.

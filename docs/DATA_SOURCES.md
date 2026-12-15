# Data sources (Phase 0)

Goal: free, historical, global ADS-B data that includes the navigation integrity
fields **NIC** (Navigation Integrity Category) and **NACp** (Navigation Accuracy
Category for Position), ideally for many days so we can build time series.

Research date: 2026-12-16. Claims below come from the sources' own pages; items I did
not verify are marked *unverified*.

## Comparison

| | adsb.lol `globe_history` | ADS-B Exchange free samples | OpenSky Network (Trino) |
|---|---|---|---|
| Coverage | Any day, "since the beginning", daily | **Only the 1st of each month** | Full history |
| Access | Public GitHub releases, no account | Public HTTP, no account | **Registration + data-access request approved by OpenSky** |
| Format | One tar per day of readsb `traces/` (one JSON per aircraft per day; each point carries an aircraft-details object with `nic`, `nac_p`, ...) | Snapshots of all aircraft, JSON, every 5 s (`readsb-hist/YYYY/MM/DD/HHMMSSZ.json.gz`) | SQL tables (`state_vectors_data4`, etc.) |
| Size per day | About 3.2 GB compressed (two release parts: 2.0 GB + 1.2 GB, checked on a 2025-12-30 release) | About 0.7 MB per snapshot, so roughly 12 GB/day if all 17,280 are used; we would take 1 per minute | Query-based (no bulk download) |
| NIC / NACp present? | Yes (`nac_p` is named in the adsb.lol docs; `nic` in traces) | Yes. In one snapshot (2023-05-01 00:00Z): 10,256 aircraft, 8,548 with `nac_p`, 9,445 with `nic`/position | *Unverified*. State vectors are documented without NIC/NACp; the raw-message tables may have them |
| Licence | **ODbL 1.0** (stated on the dataset page) | No licence text found; offered "for testing and evaluation" | Research / non-commercial; cite the OpenSky paper |
| Needs me to sign up or accept terms? | No | No | **Yes, so it was not used** |

## Decision

- **Primary: adsb.lol `globe_history`.** It is the only option with an open licence,
  daily granularity (needed to see jamming events start and stop), no account, and the
  fields we need. Cost: a ~3 GB download per day, so we process each day once, keep a
  small Parquet and delete the raw tar.
- **Fallback: ADS-B Exchange free samples (1st of month).** Much simpler format and
  smaller if we subsample (1 snapshot per minute is ~1 GB/day), good for a single-day
  demo or if adsb.lol releases are missing. No time series beyond monthly points, and
  the licence is unclear, so it is for evaluation only and would be flagged in the README.
- **Rejected: OpenSky.** Needs registration and approval by OpenSky; I do not create
  accounts. It could be added later by the project owner.

## Context: what gpsjam.org does

From its FAQ: per hexagon, per 24 h, the share of aircraft reporting low navigation
accuracy. Green: over 98% of aircraft good; yellow: 2% to 10% low; red: over 10% low.
Its data come from airplanes.live and ADS-B Exchange, de-duplicated per aircraft. Our
baseline map (Phase 2) reuses these thresholds so results are comparable.

## Sources

- adsb.lol historical archive: https://www.adsb.lol/docs/open-data/historical/
- adsb.lol releases: https://github.com/adsblol/globe_history_2025/releases
- ADS-B Exchange sample data: https://www.adsbexchange.com/data-products/sample-data/
- OpenSky Trino docs: https://openskynetwork.github.io/opensky-api/trino.html
- GPSJAM FAQ: https://gpsjam.org/faq/

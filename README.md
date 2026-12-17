# GNSS Jamming Detection using ADS-B

> Finding where satellite navigation (GPS, Galileo and others) is being jammed around the world, using signals broadcast by airplanes.

![Daily hotspot map, 12-22 June 2025](docs/img/hotspots.gif)

*Red = more than 10% of aircraft in the hexagon report degraded navigation accuracy; yellow = 2-10%; white outline = a newly detected event; blue circle = estimated jammer location with its 95% uncertainty.*

Aircraft broadcast ADS-B messages that include how much they trust their own GNSS position (the **NIC** and **NACp** fields). When many aircraft in the same area report degraded integrity at the same time, interference in the GNSS band is the likely cause. [GPSJAM](https://gpsjam.org) pioneered this kind of map. This project adds three things on top of that baseline:

1. **Noise filtering**: ignore single faulty transponders.
2. **Automatic detection of new events**: a statistical detector and an Isolation Forest, compared honestly.
3. **Jammer localisation with uncertainty**: a line-of-sight model that uses the altitude at which aircraft become affected.

> **GNSS, not GPS.** Jammers usually hit the shared L1 band (GPS L1, Galileo E1, BeiDou B1C, nearby GLONASS), so this detects *GNSS-band interference*. ADS-B carries one integrity value per aircraft and no constellation information, so it cannot say which constellation is affected. See [docs/LEARNING.md](docs/LEARNING.md).

## Reading the maps
An empty area is not a clean area. Every map uses these states: **no coverage** (hatched grey, or blank: nobody
heard any aircraft), **too few aircraft** to judge (light grey), **clean** (green), **degraded** (yellow 2-10%,
red over 10% of aircraft) and **suspected spoofing** (violet, not computed yet).

## Try it
```bash
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```
The app reads only the 0.8 MB of precomputed files in `data/demo/`. Hosting it for free takes three steps, see [docs/DEPLOY.md](docs/DEPLOY.md) (live URL: *not deployed yet*).

## How it works
```mermaid
flowchart LR
    A[adsb.lol daily archive<br/>ODbL, ~3 GB/day] --> B[Parse traces<br/>1 report/aircraft/min<br/>Parquet, 10.8M rows/day]
    B --> C[Noise filter<br/>faulty transponder =<br/>bad while peers are fine]
    C --> D[H3 hexagons res 4<br/>% aircraft with NACp &lt; 8]
    D --> E[Baseline map<br/>gpsjam-style classes]
    D --> F[Event detection<br/>robust z-score vs own past<br/>+ Isolation Forest]
    F --> G[Localisation<br/>likelihood over lat, lon,<br/>strength; altitude onset]
    E --> H[Streamlit demo<br/>data/demo/ 0.8 MB]
    F --> H
    G --> H
```

| Step | Code | Detail |
|---|---|---|
| Data | `download.py`, `parse.py` | Streams the daily tar, carries NIC/NACp forward between messages, keeps one point per aircraft per minute |
| Baseline | `hexbin.py`, `render.py` | Aircraft per H3 hex and the share with NACp below 8 (at least half of its reports in that hex) |
| Noise | `noise.py` | Leave-one-out comparison of each aircraft with the other aircraft in its hex and hour |
| Events | `detect_stat.py`, `detect_ml.py`, `benchmark.py` | Robust z-score against the hex's own previous 7 days; Isolation Forest as second opinion |
| Location | `locate.py` | Max-likelihood over (lat, lon, strength) using radio horizon ~ sqrt(altitude) |
| Demo | `build_demo.py`, `app/` | Precomputes small files and serves them |

## Results (adsb.lol data, 12-22 June 2025)
- **Baseline map, 15 June.** The Baltic / Kaliningrad / Gulf of Finland area is 58% red hexes and the Black Sea 59%, against 0.9% for the contiguous US and 0.3% for Iberia + France (hexes with at least 5 aircraft, before noise filtering). ![Regions](docs/img/baseline_regions_2025-06-15.png)
- **Noise filter.** On 15 June 773 of 55,482 aircraft were labelled faulty transponders. Removing them cut red hexes worldwide by 19% but in the Baltic by only 4%, so it removes mostly noise and keeps real hotspots.
- **Event detection.** 56 candidate events of 3 or more hexes over 11 days; 34 were also flagged by the Isolation Forest. The largest is 16-21 June over the Strait of Hormuz / southern Persian Gulf (17 hexes, 6,444 aircraft, peak 44% degraded).
- **ML vs statistics: the ML model did not win.** It needs a looser threshold to match the statistical detector on simulated events, and even then they share only 256 flagged hex-days (ML 1,511, statistical 940). Details in [docs/DETECTOR_COMPARISON.md](docs/DETECTOR_COMPARISON.md).
- **Threshold sensitivity.** The NACp cutoff and the minimum aircraft count change the picture a lot; the baseline length barely does. See [docs/SENSITIVITY.md](docs/SENSITIVITY.md).
- **Localisation.** On simulated jammers over real Baltic flight geometry: median error 3.6 km (7.3 km when the model is deliberately wrong) against about 117 km for a plain centroid. With the wrong model the stated 95% region held the truth only 6 times in 10, so it is too confident. On the real Kaliningrad area the estimate is roughly 50 km from the city and its uncertainty circle does not cover it.

## Limitations (please read)
- **No ground truth.** I have no verified list of jammer events or positions. "Events" and "locations" are model output; the real-world examples above were not checked against official sources.
- **Coverage is uneven.** Data comes from volunteer receivers and only from aircraft that fly. No data over oceans, much of Africa, or closed airspace (Iran, Iraq and Israel were largely closed in mid-June 2025). No data is not "no jamming".
- **Hand-picked thresholds** (NACp < 8, 50% share, 5 aircraft, z >= 4). They were checked against known regions, not tuned on labelled data, and results are sensitive to two of them ([docs/SENSITIVITY.md](docs/SENSITIVITY.md)).
- **Short history.** 11 days. Both detectors would improve with months of baseline.
- **One value per aircraft.** NACp cannot separate constellations, jamming from spoofing, or interference from receiver faults beyond the peer test.
- **Idealised localisation model.** One stationary ground jammer, line of sight, no terrain; reports from one aircraft are correlated, so intervals are optimistic.

## Run the full pipeline
```bash
python -m venv .venv && .venv\Scripts\activate         # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m gnssjam.download 2025-06-15                   # ~3 GB, ODbL
python -m gnssjam.parse 2025-06-15                      # -> data/processed/adsb_2025-06-15.parquet
python -m gnssjam.noise 2025-06-15
python -m gnssjam.hexbin 2025-06-15 --clean
python -m gnssjam.render 2025-06-15                     # maps and region validation table
python -m gnssjam.pipeline                              # hex tables for every parsed day
python -m gnssjam.detect_stat                           # event list
python -m gnssjam.benchmark 0.02                        # statistical vs ML
python -m gnssjam.compare_ml                            # what each one flags
python -m gnssjam.locate 2025-06-15 53 57 17 25         # lat_min lat_max lon_min lon_max
python -m gnssjam.build_demo                            # data/demo/
python -m gnssjam.sensitivity                          # threshold sweeps
pytest
```
Days are UTC days.
Raw and processed data stay out of git (`data/raw`, `data/processed`); small samples are in `data/sample/`. Not every day exists in the archive (8-11 June 2025 returned 404).

## More days (backfill)
`python scripts/backfill.py` processes the days in `scripts/backfill_days.txt` one at a time, keeps about 20 MB per
day and deletes each 3.4 GB download. It resumes where it stopped and refuses to start a day with under 15 GB free.
Details and the PowerShell commands: [docs/PLAN.md](docs/PLAN.md). Coverage check for India:
[docs/INDIA_COVERAGE.md](docs/INDIA_COVERAGE.md).

## Field guide
A step-by-step guide with interactive figures lives in `docs/` (chapters 00-05 so far). Preview it with
`python -m http.server -d docs 8000`. Its numbers come from `python scripts/guide_data.py`.

## Learn more
- [docs/LEARNING.md](docs/LEARNING.md): GNSS and ADS-B concepts, one section per build step, with review questions
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md): source comparison and why adsb.lol
- [docs/DETECTOR_COMPARISON.md](docs/DETECTOR_COMPARISON.md), [docs/SENSITIVITY.md](docs/SENSITIVITY.md), [docs/PLAN.md](docs/PLAN.md), [docs/POST_DRAFT.md](docs/POST_DRAFT.md)

## Credits and licences
- **Idea and baseline thresholds:** [GPSJAM](https://gpsjam.org) by John Wiseman, which also uses ADS-B and hexagons.
- **Data:** [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) historical archive, Open Database Licence (ODbL) 1.0. Derived tables in `data/sample/` and `data/demo/` are aggregates of that data and remain under ODbL; please credit adsb.lol contributors.
- **Fallback source (not used for results):** ADS-B Exchange free first-of-month samples, for evaluation only.
- **Libraries:** DuckDB, PyArrow, H3, scikit-learn, Streamlit, pydeck, matplotlib.
- **Code licence:** MIT, see [LICENSE](LICENSE). The licence does not cover the data.

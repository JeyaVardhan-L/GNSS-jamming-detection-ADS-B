# GNSS Jamming Detection using ADS-B

![The demo app: coverage, degraded hexagons, events and source estimates for 15 June 2025](docs/img/app.png)

*The Streamlit app on 15 June 2025. Hatched grey: nobody heard any aircraft. Light grey: too few aircraft to judge. Green: clean. Yellow and red: degraded. Violet: suspected spoofing. Blue circles: estimated interference sources with a 90% region. The "View" box in the sidebar switches to the four case studies.*

**Summary.** Aircraft broadcast how much they trust their own satellite-navigation position (ADS-B NACp). When many aircraft in one area report poor accuracy at the same time, interference in the GNSS band is the likely cause. This project turns one day of the adsb.lol archive into hexagon maps of that signal, separates "no data" from "clean", flags hexagons that got much worse than their own recent past, scores the detector against publicly documented incidents, adds a separate suspected-spoofing layer, and estimates where interference sources are with a stated uncertainty. It is a study of what ADS-B can and cannot show, built on 12 days of data. It does not locate jammers with confidence, and where the evidence is thin the README says so.

**Read the guide first:** [the field guide, live](https://jeyavardhan-l.github.io/GNSS-jamming-detection-ADS-B/) ([source](docs/index.html)) (chapters 00 to 22, an [annotated source reader](docs/source.html), [38 interview questions](docs/questions.html) and a [glossary](docs/glossary.html), all in `docs/`; enable GitHub Pages from `main` / `docs` to serve it, or run `python -m http.server -d docs 8000`).

> **GNSS, not GPS.** Jammers usually hit the shared L1 band (GPS L1, Galileo E1, BeiDou B1C, nearby GLONASS), so this detects *GNSS-band interference*. ADS-B carries one integrity value per aircraft and no constellation information, so it cannot say which constellation is affected, and it cannot by itself tell jamming from spoofing. See [docs/SPOOFING.md](docs/SPOOFING.md).

## Results

**Data window.** The processed days are **12 to 22 June 2025** (11 consecutive days) and **5 November 2025** (one day). Nothing else has been processed: of the 183 calendar days from 1 June to 30 November 2025, 171 are unsampled, which means unknown and not clean. The archive had no file for 8 to 11 June 2025. The longer backfill (`scripts/backfill.py`, 156 planned days in `scripts/backfill_days.txt`) has not been run; the command is at the top of [docs/PLAN.md](docs/PLAN.md). Every number below is from the processed days, and re-running the analyses after the backfill will change them. Day 5 November has no 7-day history, so the event detector cannot flag on it.

![Daily hotspot map, 12-22 June 2025](docs/img/hotspots.gif)

### Validation against documented incidents
18 labelled incidents were collected from sources that were read ([docs/LABELS.md](docs/LABELS.md)). Only **four** have a date and a place inside the data window: the Strait of Hormuz advisories of 16, 17, 18 and 20 June 2025 (UKMTO and JMIC). The other 14 are aggregate reports (EASA, the Council of the EU, Indian parliamentary replies) or lie outside the window, so they give context and never count as recall or false-alarm truth. Quiet control regions are the contiguous US, Iberia with France, and Germany.

| Detector | Alerts | Recall (4 labels) | False alarm rate in controls |
|---|---|---|---|
| Statistical (robust z-score, default) | 940 | 4 of 4 | 0.046% (36 of 77,994 hex-days) |
| Isolation Forest, same number of alerts | 940 | 4 of 4 | 0.026% (20) |
| Isolation Forest, its default rate | 298 | 4 of 4 | 0.006% (5) |
| Plain red threshold, no history | 10,282 | 4 of 4 | 0.69% (536) |

All detectors find all four, which says little: the Gulf was among the worst places in the data. The informative column is false alarms, where the statistical rule raises about 15 times fewer alerts in quiet regions than the plain threshold. Those labels cite maps drawn from ADS-B too, so they are not independent of this method. The first flag in the Gulf boxes was on 15 June, one day before the first advisory; the detector needs three days of history so it could not flag earlier. [docs/VALIDATION.md](docs/VALIDATION.md)

### Threshold sensitivity
The NACp cutoff matters most. Moving it from 8 to 9 multiplies red hexagon-days by about 12 and raises control false alarms from 0.046% to 0.46%; a cutoff of 10 loses all four labels. The minimum aircraft per hexagon matters a lot (84 events at 3 aircraft, 10 at 20). The z cutoff changes how many alerts there are, not where the hotspots are. The share of bad reports per aircraft is mild. The baseline length barely matters, but with 11 days a 10-day and a 14-day baseline cannot differ, so that is not evidence that it never matters. The defaults are kept: they are not shown to be correct, only to sit on the stable side of the NACp 9 jump. [docs/SENSITIVITY.md](docs/SENSITIVITY.md)

### Isolation Forest versus statistics
The forest is kept as a comparison only. At the same alert count the two share 132 of 940 alerts (Jaccard 0.08). The forest flags hexagons that are usually degraded (92% of its alerts); the statistical rule flags jumps above a hexagon's own normal. The labels cannot say which question matters. The simple rule matched the forest on recall and the forest did not beat it on anything measured. [docs/DETECTOR_COMPARISON.md](docs/DETECTOR_COMPARISON.md)

### Spoofing layer
NACp cannot identify spoofing, so a separate set of track checks looks for impossible jumps, clusters of aircraft reporting the same wrong position, altitude disagreement and "confident but wrong" tracks. A hexagon-day is *suspected spoofing* when at least 3 aircraft are flagged by jump or cluster checks and they are at least 10% of its aircraft. Result for 12 to 22 June 2025: 142 suspected hexagon-days in the whole scan. 132 fall in the named regions: 84 in the Baltic around Kaliningrad, 39 off Lebanon and northern Israel, 9 in the Gulf. None fall in the US or Iberia and France controls. The other 10 are outside every named region (7 near 14.4°N 98°E on the Myanmar–Thailand border, 3 in central Russia) and were not investigated. There is no dated spoofing label inside the window, so this is consistent with reports of spoofing in those regions and is not validated. [docs/SPOOFING.md](docs/SPOOFING.md)

### Localisation
The old method (likelihood over all reports) is compared with a transition-point method (where an aircraft loses and regains integrity, non-linear least squares on radio-horizon circles, DBSCAN for several jammers, bootstrap 90% region). On simulated jammers the median error for one strong jammer is 5.9 km (old method 45.5 km). For a weak jammer the new method is wrong by 313 km unless the horizon scale is fitted. Two jammers are found at 78 km median error, which is not good. The 90% region held the truth in 22 of 24 simulated trials. On the real Baltic data of 12 June 2025 the old method gave two answers 459 km apart on the same data, so it is not repeatable there; the new method's multi-jammer fit gives two clusters in the wider box of docs/LOCALISATION.md and four in the Baltic case-study box, all in the open sea west of Kaliningrad and Lithuania. There is no ground truth, so these are estimates, not jammer sites. [docs/LOCALISATION.md](docs/LOCALISATION.md)

## Case studies
Each has a guide chapter and a section in [docs/CASE_STUDIES.md](docs/CASE_STUDIES.md). The boxes are ours, drawn only to summarise. The degraded share is the share of aircraft in judged hexagons (five or more aircraft).

### Baltic and Kaliningrad ([chapter 13](docs/baltic.html))
The best-covered region. 12% to 21% of aircraft were degraded on every day of 12 to 22 June and 6.5% on 5 November, against 0.8% in the US control. Sources (Council of the EU note, 21 May 2025; EASA SIB 2022-02R3) are aggregates, so none scores the detector. The event detector found 3 events, because persistent interference is its own baseline. 84 suspected spoofing hexagon-days sit around Kaliningrad. The multi-jammer fit gives four clusters between 54.9 and 56.3 N, 19.4 and 19.8 E.

### Eastern Mediterranean and the Strait of Hormuz ([chapter 14](docs/emed-hormuz.html))
At Hormuz, UKMTO advisory 023-25 and JMIC updates 006, 007 and 009 (16 to 20 June 2025) describe interference in the same place and days as the largest event the detector found (16 to 21 June, 17 hexagons, 6,444 aircraft, peak 44%). The degraded share in the box averaged 2.5% on 12 to 15 June and 10.6% on 18 to 22 June. The evidence supports the event, with the caveat that the JMIC maps are made from ADS-B as well. The Eastern Mediterranean (3% to 10%) has only EASA's general statement as a source; 39 suspected spoofing hexagon-days lie off Lebanon and northern Israel.

### Black Sea ([chapter 15](docs/blacksea.html))
28% to 35% of aircraft degraded, the highest steady level of the four regions, but only about a fifth of the box could be judged. One regulator source (EASA), no dated event. Two events on 20 to 22 June, no suspected spoofing hexagon-day. The localisation clusters near the Turkish coast may reflect where aircraft fly more than where a source is.

### India ([chapter 16](docs/india.html))
**Exact per-incident dates and places for the Indian reports are not public in the sources found.** The Rajya Sabha reply of 1 December 2025 gives aggregates (Amritsar, Kolkata, Mumbai, Hyderabad, Bangalore, Chennai since November 2023; spoofing near Delhi's IGI airport on approach to runway 10). The figure of about 465 incidents between November 2023 and February 2025 comes from a news summary; the document was not read, so it is low confidence and unused. Coverage was measured first ([docs/INDIA_COVERAGE.md](docs/INDIA_COVERAGE.md)): **Amritsar and Jammu have no ADS-B reports at all in this data**, so the interference reported there cannot be confirmed or refuted. Delhi is partly covered (about 64% of its box could be judged on a June day, 86% on 5 November). Its degraded share averaged 2.1% in June and was 2.7% on 5 November, inside the June range, so there is no clear rise on that one day. Eight aircraft had impossible-speed jumps in the Delhi box on 5 November against none on 12 June; that is a lead only.

## How this compares to existing work
- **GPSJAM** (John Wiseman, gpsjam.org) published daily maps of GNSS interference from ADS-B in hexagons and is the baseline and the source of the idea. Its source code was not used; the 2% and 10% colour classes follow its published classes.
- **Stanford GPS Lab**, Liu, Lo, Blanch, Chen and Walter, *Locating GNSS Interference Sources using ADS-B with Non-linear Least Squares*, NAVIGATION 72(3), 2025: only the abstract, introduction and method sections were read. This project's localisation follows a different paper that was read in full, Schaefer, Soeruer, Kippak and Sadrak, *Jammer on the Horizon*, ION GNSS+ 2023, with a different solver. The Stanford results are not described here because they were not read.
- **EUROCONTROL** work on GNSS interference: I did not open any of its documents and say nothing about them.

What is new here, in this repository: validation against labelled public incidents with control regions; a separate spoofing layer built from track checks; multi-jammer localisation with a bootstrap region whose calibration is tested on simulations; maps that keep "no coverage" and "too few aircraft" apart from "clean"; and a case study of India using official sources, including a plain statement that coverage there is too thin to judge. What is not new: ADS-B interference maps (GPSJAM), the transition-point idea and the radio-horizon circle (Schäfer et al.), and the use of Isolation Forests and robust z-scores, which are textbook tools. Nothing here is a claim to beat any of that work, and the comparison with it covers only what was read.

## Limitations (please read)
- **Short history.** 12 days in two blocks. Trends, durations and recurring hotspots need the backfill; chapter 19 of the guide shows the code and says how little the sample supports.
- **Almost no labelled truth.** Four dated, located incidents, all in one region, and they depend on ADS-B maps. Recall of 4 of 4 is a weak test. False alarm rates assume the control regions were quiet, which is not proof.
- **Coverage is uneven.** Volunteer receivers and flying aircraft only. No data over oceans, much of Africa or closed airspace, and none at all at Amritsar and Jammu. No data is not "no jamming".
- **Hand-picked thresholds** (NACp below 8, 50% share, 5 aircraft, z of 4). Sensitive to the NACp cutoff and the minimum aircraft count.
- **One value per aircraft.** NACp cannot separate constellations, nor jamming from spoofing; the spoofing layer is a set of heuristics with no validated label.
- **Localisation is idealised.** One strong, stationary, line-of-sight source; no terrain; a weak jammer breaks it unless the scale is fitted; aircraft routes shape where transitions fall; the bootstrap region ignores model error. Transition points exist only for 12 June and 5 November 2025.
- **Not tested.** Hour-scale events, anything before June 2025 or between the processed days, and any independent source for the Baltic and Black Sea events.

## Try it
```bash
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```
The app reads only the small files in `data/demo/` (about 0.8 MB). It is not deployed yet: [docs/DEPLOY.md](docs/DEPLOY.md) has the click-by-click steps for Streamlit Community Cloud.

## How it works
```mermaid
flowchart LR
    A[adsb.lol daily archive<br/>ODbL, ~3 GB/day] --> B[Parse traces<br/>1 report/aircraft/min]
    B --> C[Noise filter<br/>faulty transponder =<br/>bad while peers are fine]
    C --> D[H3 hexagons res 4<br/>% aircraft with NACp &lt; 8]
    D --> E[Coverage states<br/>and baseline map]
    D --> F[Event detection<br/>robust z-score vs own past<br/>Isolation Forest as comparison]
    B --> S[Spoofing checks<br/>jumps, clusters, altitude]
    B --> T[Transition points<br/>loss and recovery of integrity]
    T --> G[Localisation<br/>least squares + bootstrap]
    E --> H[Streamlit demo<br/>data/demo/]
    F --> H
    S --> H
    G --> H
```

| Step | Code | Detail |
|---|---|---|
| Data | `download.py`, `parse.py`, `backfill.py` | Streams the daily tar; one point per aircraft per minute; the backfill keeps about 20 MB per day and deletes each download |
| Hexagons and coverage | `hexbin.py`, `coverage.py`, `region_coverage.py` | Aircraft per H3 hexagon; five states: no coverage, too few, clean, degraded, suspected spoofing |
| Noise | `noise.py` | Leave-one-out comparison of each aircraft with its hexagon peers |
| Events | `detect_stat.py`, `detect_ml.py`, `trends.py` | Robust z-score against the hexagon's own previous 7 days; Isolation Forest as comparison |
| Labels and scores | `labels.py`, `label_metrics.py`, `sensitivity.py`, `compare_ml.py` | Incident file, recall, control false alarms, threshold sweeps |
| Spoofing | `spoofing.py`, `spoof_scan.py`, `spoof_report.py` | Per-track checks, per-hexagon summaries |
| Localisation | `locate.py` (old), `locate_nls.py` (new) | Likelihood versus transition-point least squares |
| Case studies | `case_studies.py`, `demo_extras.py` | Per-region summaries and the small app files |
| App and guide | `app/`, `docs/`, `scripts/guide_data.py` | Streamlit demo and the field guide |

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
python -m gnssjam.label_metrics                         # recall and control false alarms
python -m gnssjam.sensitivity                           # threshold sweeps
python -m gnssjam.compare_ml                            # statistics versus Isolation Forest
python -m gnssjam.case_studies                          # per-region summaries and localisation
python -m gnssjam.trends                                # weekly counts, durations, calendar
python -m gnssjam.build_demo && python -m gnssjam.demo_extras   # data/demo/
python scripts/guide_data.py                            # numbers in the field guide
pytest
```
Days are UTC days. Raw and processed data stay out of git (`data/raw`, `data/processed`); small samples are in `data/sample/` and `data/demo/`. Chapter 21 of the guide lists the full set of commands with the output to expect.

## More days (backfill)
`python scripts/backfill.py` processes the days in `scripts/backfill_days.txt` one at a time, keeps about 20 MB per day and deletes each 3.4 GB download. It resumes where it stopped and refuses to start a day with under 15 GB free. Log: `data/backfill_log.csv`. The PowerShell command is at the top of [docs/PLAN.md](docs/PLAN.md).

## Learn more
- [docs/LEARNING.md](docs/LEARNING.md): GNSS and ADS-B concepts, with review questions
- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md), [docs/LABELS.md](docs/LABELS.md), [docs/LOCALISATION_LITERATURE.md](docs/LOCALISATION_LITERATURE.md), [docs/PLAN.md](docs/PLAN.md)

## Credits and licences
- **Idea and baseline thresholds:** [GPSJAM](https://gpsjam.org) by John Wiseman.
- **Data:** [adsb.lol](https://www.adsb.lol/docs/open-data/historical/) historical archive, Open Database Licence (ODbL) 1.0. Derived tables in `data/sample/` and `data/demo/` are aggregates of that data and remain under ODbL; please credit adsb.lol contributors.
- **Libraries:** DuckDB, PyArrow, H3, scikit-learn, SciPy, Streamlit, pydeck, matplotlib.
- **Code licence:** MIT, see [LICENSE](LICENSE). The licence does not cover the data.

# Learning log

> **Correction, 17 December 2026.** Until today the daily tables were grouped in the computer's local time zone
> (IST) instead of UTC, so each "day" was split across two windows. Figures quoted in the sections below come
> from that run. Corrected values: 15 June has 25,915 hexes and 896 red after noise filtering (1,101 before it);
> 773 of 55,482 aircraft are faulty; before filtering, Baltic red 58%, Black Sea 59%, US 0.9%, Iberia + France 0.3%; 56 events of
> 3+ hexes (34 also found by the ML model); simulated localisation median error 3.6 km, or 7.3 km with a wrong
> model, where the 95% region held the truth 6 times in 10. The fix is `src/gnssjam/db.py`, with a test.

Start here, then read the chunk sections in order. Each section says what a build step does, the key concept,
which files to read, and 2-3 questions you should be able to answer.

## Big picture: GNSS, ADS-B and what this project can and cannot say

**GNSS vs GPS.** GNSS (Global Navigation Satellite System) is the general term. GPS is the US system; Galileo
(EU), BeiDou (China) and GLONASS (Russia) are others. A phone or aircraft receiver typically listens to several.

**Why jammers hit them all.** Civil signals sit in a few shared frequency bands. The most used is L1/E1/B1
around 1575.42 MHz: GPS L1 C/A, Galileo E1 and BeiDou B1C share it exactly, and GLONASS G1 sits nearby
(about 1602 MHz). GNSS signals arrive extremely weak (roughly 1e-16 W at the antenna), so a cheap jammer of a few
watts can drown them over tens of kilometres. A jammer aimed at "GPS" in practice blocks the whole L1 region.
That is why this project says **GNSS-band interference**.

**Why ADS-B cannot separate individual constellations.**
1. *One number per aircraft.* An ADS-B message carries a single NACp and a single NIC. The aircraft's GNSS
   receiver has already fused whatever satellites it tracks into one position solution and one accuracy estimate.
2. *No constellation field.* The message does not say which systems or satellites were used.
3. *Same band, same effect.* Because GPS L1, Galileo E1 and BeiDou B1C overlap, a wideband L1 jammer degrades them
   together, so there is nothing to tell them apart even in principle.
4. *Other causes look the same.* A low NACp can also come from a faulty receiver, a bad antenna install, poor
   satellite geometry or loss of the augmentation system. We filter some of these (the peer test) but cannot prove
   interference from ADS-B alone.
5. *Spoofing is different.* Spoofing (fake signals) can leave NACp *high* while position is wrong, so this method
   mainly sees jamming-like loss of accuracy, not spoofing.
To separate constellations you would need receiver-level data (per-satellite signal strength, C/N0) or a
spectrum monitor, not ADS-B.

**The two ADS-B fields.**
- *NACp* (Navigation Accuracy Category, Position): 11 means better than 3 m; 8 is about 93 m (0.05 NM); 0 is
  unknown or worse than 10 NM. We call an aircraft *degraded* when NACp < 8.
- *NIC* (Navigation Integrity Category): the radius within which the aircraft is confident its true position lies.

**Glossary.** *H3*: hexagonal global grid (we use resolution 4, ~22 km edge). *Hotspot*: a hex that is persistently
bad. *Event*: a hex that is much worse than its own recent past. *Peer test*: comparing one aircraft with the
others in the same hex and hour. *Likelihood region*: the set of locations the data cannot rule out.

**Suggested reading order.** DATA_SOURCES, then chunks 3 (parse), 5 (hexbin), 6 (maps), 7 (noise), 8-9
(detectors), 10 (localisation), then the app. The three questions per chunk make a good self-test; answer them
without looking.

## Chunk 1: Data source research

**What it does.** Compares where free historical ADS-B data can come from and picks one.

**Key concept.** ADS-B is a broadcast: each aircraft transmits its GNSS-derived position
plus how much it trusts that position. Two fields matter:
- **NIC** (Navigation Integrity Category): a bound on the position error that the
  aircraft's receiver is confident about (the "containment radius").
- **NACp** (Navigation Accuracy Category for Position): the estimated accuracy of the
  position. Higher is better; NACp 0 means "unknown or worse than 10 nautical miles".

When a GNSS receiver is jammed, it loses satellite signal and these values fall. The
data choice is mostly about practicality: licence, size, and whether you get daily data.

**Read.** [docs/DATA_SOURCES.md](DATA_SOURCES.md)

**Questions.**
1. Why did we reject OpenSky even though its data is larger and more complete?
2. Why is a "1st of the month only" source a poor fit for event detection?
3. What do NIC and NACp each describe, and why does jamming lower them?

## Chunk 2: Project scaffold

**What it does.** Sets up a Python package with a `src/` layout, dependency list, git
ignore rules for big data, a smoke test and a README skeleton.

**Key concept.** The `src/` layout forces you to install the package (`pip install -e .`)
so tests import the same code users run. Raw data never goes in git: `data/raw` and
`data/processed` are ignored, only tiny files in `data/sample` are committed so the repo
stays small. `config.py` also holds the first GNSS constants: what NACp and NIC mean
and the "degraded" cut-off (NACp below 8), which Phase 2 will revisit.

**Read.** `pyproject.toml`, `src/gnssjam/config.py`, `.gitignore`

**Questions.**
1. Why keep `data/raw` out of git but commit `data/sample`?
2. What does NACp = 0 tell you about the aircraft's navigation solution?
3. Why can this project say "GNSS-band interference" but not "GPS jamming"?

## Chunk 3: Download and parse one day

**What it does.** `download.py` fetches one day of the adsb.lol archive (about 3 GB, two tar
parts). `parse.py` streams the tar, decodes each aircraft's trace file and writes a Parquet
table: timestamp, aircraft id, lat, lon, altitudes, ground speed, NIC, NACp, NIC-baro, SIL,
ADS-B version, source. First day processed: 2025-06-15 (10.8 M rows, 59,644 aircraft, 200 MB).

**Key concepts.**
- *Carry-forward*: the integrity fields (`nic`, `nac_p`) appear only on some trace points, but
  the aircraft keeps broadcasting the last value, so we copy it onto the points in between.
- *Downsampling*: one point per aircraft per minute. Jamming lasts hours and spans many aircraft,
  so this loses nothing useful and cuts the data about 20x.
- *Data hygiene*: trace files can start before the UTC day, and a few NACp values are impossible
  (12 when the maximum is 11). Both are removed so one file equals exactly one UTC day.
- *Streaming*: the tar is never unpacked to disk; worker processes decode the JSON in parallel.

**Read.** `src/gnssjam/download.py`, `src/gnssjam/parse.py`, `tests/test_parse.py`

**Questions.**
1. Why do we copy NACp forward from the last message instead of leaving gaps?
2. What would go wrong if we kept trace points from the previous day in a "day" file?
3. Why is one-minute sampling enough for hex-level jamming statistics?

## Chunk 4: Sanity checks and sample data

**What it does.** `sanity.py` draws four checks on the parsed day and writes a ~1 MB sample
Parquet (6 hours over the Baltic, Eastern Mediterranean and Persian Gulf) that is small enough to
commit, so tests and the demo work without the 3 GB download.
Plot: `docs/img/sanity_2025-06-15.png`.

**What the plots tell us (2025-06-15).**
- NACp is concentrated at 9-11 (good GNSS). About 2% of airborne reports are below 8.
  There is a separate spike at NACp 0: that value means "unknown or worse than 10 NM", the
  typical value when a receiver loses its solution, and also what some old transponders report.
- Reports per hour follow a smooth day/night traffic curve with no gaps.
- Coverage is where volunteer receivers exist (US, Europe, parts of Asia and Australia). Oceans
  and large parts of Africa are blank. **No data does not mean no jamming.**
- In the map, degraded points are drawn at 20% and good points at 1%, so red looks denser than it is.
  It is only a visual check that degraded reports cluster instead of spreading uniformly.

**Key concept.** Sanity-check before modelling: distribution of the key fields, time coverage,
spatial coverage. Coverage bias matters later: our statistics are only valid where aircraft and
receivers exist.

**Read.** `src/gnssjam/sanity.py`, `docs/img/sanity_2025-06-15.png`

**Questions.**
1. Why is NACp = 0 a different kind of value from NACp = 5?
2. Why can't we say "no jamming" over the Atlantic from this data?
3. Why did we draw degraded points at a higher sampling rate than good ones, and what's the catch?

## Chunk 5: H3 hexagon baseline (no ML)

**What it does.** `hexbin.py` assigns every report to an H3 hexagon (resolution 4, about 22 km
edge) and, per hexagon and day, counts aircraft and the percentage with degraded integrity
(NACp below 8 for at least half of that aircraft's reports in the hex). Output:
`hex_day_<date>.parquet`; a copy for 2025-06-15 is committed in `data/sample/`.
It also supports hourly windows, which the event detector will use.

**Key concepts.**
- *H3* is a global hexagonal grid. Hexagons are good for maps and statistics: every neighbour is
  the same distance away, and one hex has a stable id you can join on.
- *Why count aircraft, not reports.* A slow or circling aircraft sends many reports. We count each
  aircraft once per hex so one bad transponder circling an airport cannot fake a hotspot.
- *gpsjam-style classes*: green (up to 2% bad), yellow (2-10%), red (over 10%). Hexes with fewer than
  5 aircraft are "unknown": percentages from 2 or 3 aircraft are meaningless.
- *Our choices, not gpsjam's:* the NACp < 8 threshold, the 50% share rule and the 5-aircraft minimum.
  Chunk 6 checks them against known jamming regions.

**First result (2025-06-15).** 47,183 hexes; 1,796 red. The worst ones sit near the Gulf of Finland /
Saint Petersburg (59-60 N, 28-33 E), near Moscow, and on the Black Sea coast of Turkey (42.2 N, 36.3 E).
All are areas widely reported to have GNSS interference.

**Read.** `src/gnssjam/hexbin.py`, `src/gnssjam/config.py` (Hex baseline section), `tests/test_hexbin.py`

**Questions.**
1. Why use "share of an aircraft's reports" instead of "any bad report"?
2. Why can a hexagon with 100% degraded aircraft still be "unknown"?
3. What does a larger H3 resolution number do to hex size, and what trade-off does that bring?

## Chunk 6: Baseline map and validation

**What it does.** `render.py` draws the hex table as static PNGs (`docs/img/baseline_world_*.png`,
`docs/img/baseline_regions_*.png`) and an interactive Folium map (kept out of git, 6 MB), and prints a
validation table: share of red/yellow hexes in known jamming regions versus quiet control regions.

**Validation, 2025-06-15 (hexes with at least 5 aircraft):**

| Region | Hexes | Red % | Yellow % | Worst hex % |
|---|---|---|---|---|
| Baltic / Kaliningrad / Gulf of Finland | 799 | 52.2 | 19.1 | 100 |
| Eastern Mediterranean / Levant | 431 | 33.4 | 34.3 | 60 |
| Persian Gulf / Iraq / Iran | 284 | 3.5 | 45.1 | 35.7 |
| Black Sea | 266 | 53.8 | 28.6 | 100 |
| Control: contiguous US | 11,126 | 0.8 | 4.9 | 77.8 |
| Control: Iberia + France | 2,245 | 0.5 | 7.2 | 20.0 |

Known regions light up (a large red area from the Baltic Sea into Poland and Sweden, the Levant coast,
the Turkish Black Sea coast); controls are almost entirely green, which supports the thresholds.

**Honest caveats.**
- Persian Gulf looks mild mainly because there is little data: Iranian, Iraqi and Israeli airspace was
  largely closed that week (conflict began 13 June 2025) and receiver coverage there is thin. Few aircraft
  means unknown hexes, not clean air.
- The US control has a "worst" hex at 77.8% bad. That is a single hex with few aircraft, probably a faulty
  or old transponder. This is exactly the noise that Chunk 7 (noise filtering) has to remove.
- Straight stripes across the map are flight corridors, where hexes are only crossed at one altitude/line.

**Key concept.** Validation by known cases and controls: show positives light up and negatives stay quiet.
It is a sanity check, not a proof, because we have no ground truth for jammer locations.

**Read.** `src/gnssjam/render.py` (validate and draw), the two PNGs in `docs/img/`.

**Questions.**
1. Why include control regions in a validation, and what does "worst hex 77.8%" in the US tell you?
2. Why does the Persian Gulf show a lower red percentage even though jamming is common there?
3. What can a hex map NOT tell you about where the jammer actually is?

## Chunk 7: Noise filtering (faulty transponders)

**What it does.** `noise.py` labels every aircraft for a day by comparing its own NACp reports with its
*peers*: the other aircraft in the same hex and hour (leave-one-out, so it never votes on itself).
- `faulty`: bad in at least 60% of its reports while peers are bad in at most 10%.
- `regional`: equally bad, but peers are bad too, so this is real interference.
- also `ok`, `too_few_reports` and `bad_unverifiable` (no peers to compare with).
`python -m gnssjam.hexbin <date> --clean` then rebuilds the hex map without the faulty aircraft.

**Result, 2025-06-15.** Of 55,482 aircraft: 765 faulty (1.4%; average 96% bad, peers 3.7%, 30% use the old
ADS-B version 0), 432 regional, 42,689 fine. Dropping the faulty ones cut red hexes worldwide from
1,796 to 1,426 (-21%) and yellow from 4,416 to 3,024. In the quiet US control red fell from 90 to 77
and in Iberia + France from 11 to 6, while the Baltic only fell from 417 to 394 hexes. So the filter
removes mostly noise and keeps the real hotspots.

**Honest limits.**
- Faulty is inferred, not known. An aircraft that only flies inside a small jammed pocket where its few
  neighbours are fine could be mislabelled. The `MIN_PEERS` rule and the thresholds are hand-picked.
- The US "worst hex" of 78% is still there: several aircraft are bad together, so it passes as regional.
  Possible causes are a local ground interferer or a group of aircraft of one type. We cannot tell.
- Version-0 transponders (ADS-B DO-260) report NACp with older semantics; a clean treatment would exclude them.

**Key concept.** Use spatial consistency as the signal: noise is aircraft-specific, interference is
place-specific. Leave-one-out stops the aircraft from contaminating its own reference.

**Read.** `src/gnssjam/noise.py`, `tests/test_noise.py`, the `clean` option in `src/gnssjam/hexbin.py`.

**Questions.**
1. Why compare an aircraft with its peers instead of just thresholding its own NACp?
2. Why is leave-one-out important when a hex has only 4 or 5 aircraft?
3. Give one real case where this filter would wrongly call an aircraft faulty.

## Chunk 8: Event detection, statistical baseline

**What it does.** `pipeline.py` builds a noise-filtered hex table for every parsed day. `detect_stat.py`
compares each hex-day with the same hex's previous 7 days using a robust z-score, then merges flagged
neighbouring hex-days into events (connected components in space and across consecutive days).

**Key concepts.**
- *Anomaly vs hotspot.* A hex that is jammed every day is a hotspot, not an event. An event is "much worse
  than usual for this hex". That is why the Baltic is mostly NOT flagged: it is always bad.
- *Robust statistics.* Median and MAD (median absolute deviation) ignore past outliers; mean and standard
  deviation would be dragged by them. `SIGMA_FLOOR = 3` points avoids dividing by ~0 for flat histories.
- *Three gates, all required:* z >= 4, level >= 10% degraded, and at least 10 points above the hex's own
  median, on at least 5 aircraft. Hand-picked; chunk 9 tests how sensitive they are.
- *Events need size.* Lone hex-days are mostly chance. Of 294 flagged hex-days only 8 events span 3+ hexes.

**Result (12-17 June 2025, only 3-5 days of history per day, so early days have little baseline).**
8 events with 3+ hexes. The biggest, from 15 to 17 June, is over the Gulf of Finland (about 60 N, 24.6 E),
8 hexes, peak 45% degraded. Others include the south-east Gulf region (25 N, 54 E, 16 June), mainland
South-East Asia near the Thailand-Cambodia area (13 N, 102 E; 15-16 June) and Western Australia. I did not verify these
against news or NOTAM sources, so they are *candidates*, not confirmed jamming events.

**Limits.** Short history, daily resolution (can't see an event that starts and stops within hours), and
no ground truth. Chunk 9 adds an ML model and compares both on synthetic injected events.

**Read.** `src/gnssjam/detect_stat.py`, `src/gnssjam/pipeline.py`, `tests/test_detect_stat.py`

**Questions.**
1. Why use median/MAD instead of mean/standard deviation for the baseline?
2. Why is persistent jamming not reported as an event, and where would it show up instead?
3. What would you lose by detecting at day resolution instead of hour resolution?

## Chunk 9: ML event detection and an honest comparison

**What it does.** `detect_ml.py` trains an Isolation Forest on features of each hex-day (level, change
versus the hex's own past, variability, aircraft count, neighbour level). `benchmark.py` compares it with the
chunk 8 statistic by injecting simulated events into quiet areas and by measuring overlap on real data.
Full tables: [DETECTOR_COMPARISON.md](DETECTOR_COMPARISON.md).

**Key concepts.**
- *Isolation Forest*: random trees isolate unusual rows in few splits; score = how quickly. It learns
  "unusual", not "jamming", and needs an alert threshold you choose.
- *No ground truth.* Without labelled events we cannot compute precision or recall on real data. Injection
  gives recall on simulated events only; false alarms on real data cannot be told from true events.
- *Fair comparison* means equal alert volume. At 0.3% the ML model looked terrible; at 2% it matched the
  statistic. Quoting only the first would be unfair, quoting only the second would hide the tuning.

**Result.** ML did not beat the statistical baseline. Both are shown, the statistic is the primary
detector, and events flagged by both are the high-confidence ones.

**Read.** `src/gnssjam/detect_ml.py`, `src/gnssjam/benchmark.py`, `docs/DETECTOR_COMPARISON.md`

**Questions.**
1. Why did the ML detector miss almost everything at a 0.3% threshold but do well at 2%?
2. What can injection tests prove, and what can't they?
3. Why is "flagged by both detectors" a reasonable confidence signal even without ground truth?

## Chunk 10: Jammer localization

**What it does.** `locate.py` estimates where a ground jammer is from the positions and altitudes of
degraded and healthy aircraft, and gives a 95% uncertainty radius. A weighted centroid of the degraded
reports is kept as a naive baseline.

**Key concepts (the GNSS part).**
- *Radio horizon.* A ground transmitter is only seen by an aircraft in line of sight; the distance grows with
  the square root of the aircraft's height (about 3.57 x sqrt(h in metres) km). So a jammer hits high aircraft
  from far away but low aircraft only when close. This **altitude onset** is the extra clue that a plain
  centroid ignores: aircraft that are fine at 3,000 m but bad at 10,000 m bracket the distance.
- *Model.* P(degraded) = background + (max - background) x sigmoid((k sqrt(h) - distance) / 15 km).
  We search a grid of (lat, lon, k) for the maximum likelihood. The uncertainty region is every grid point
  within 3.0 log-likelihood units of the best (a 95% likelihood-ratio region); we report the radius of the
  circle with the same area.
- *Each aircraft counts once* in the likelihood (reports from one aircraft are correlated), otherwise the
  confidence region would be absurdly small.

**Assumptions (all can be wrong).** One stationary isotropic ground jammer; flat earth, no terrain; line of
sight scaling with sqrt(altitude); a binary "degraded" flag; a fixed soft edge of 15 km and 2% background.

**Validation (simulation on real Baltic flight geometry, 10 random jammers each).**
- Model matches the world: median error 1.8 km, 95% region covered the truth 10/10. The centroid baseline
  was off by 114 km, because it is dragged toward air corridors.
- Misspecified world (3x softer edge, 5% background): median error 11.9 km, covered 10/10, but the errors
  (10-17 km) are close to the radii (13-22 km). Treat the circle as a lower bound on real uncertainty.
- An earlier version of the test centred the search box on the truth and got 0 km errors. That leaked
  the answer, so the box is now randomly offset. Worth remembering when you read any "perfect" result.
- Simulation says the code works, not that the physics is right: the simulated world follows the same model.

**Real examples (2025-06-15, all day, one source assumed; locations NOT verified against known jammers).**
- Kaliningrad box (53-57 N, 17-25 E): estimate (55.15 N, 20.85 E), radius 17.6 km. Kaliningrad city is at
  about 54.7 N, 20.5 E, so the estimate is roughly 50 km off, over the sea, and the circle does not cover it.
  Several emitters in that area violate the single-source assumption.
- Gulf of Finland box (59-61 N, 23-31 E): estimate (60.10 N, 27.60 E), radius 33 km.
In both cases the centroid is a few tenths of a degree away from the fit, so the two methods agree only roughly.

**Read.** `src/gnssjam/locate.py`, `tests/test_locate.py`.

**Questions.**
1. Why does the altitude at which aircraft become affected help locate the jammer?
2. Why do we count each aircraft once in the likelihood?
3. The simulation reported 1.8 km median error but the real Kaliningrad estimate looks ~50 km off. What explains the gap?

## Chunk 11: Demo dataset

**What it does.** `build_demo.py` turns the heavy pipeline output into four tiny committed files in `data/demo/`
(about 0.8 MB total) so the app starts instantly and can be hosted free, without the 3 GB downloads:
- `hexes.parquet`: yellow/red hexes with at least 5 aircraft, per day (11 days, 12-22 June 2025).
- `events.parquet`: 66 events of 3+ hexes from the statistical detector; 54 are also flagged by the ML
  model (`confirmed_by_ml`).
- `jammers.parquet`: 13 jammer estimates with uncertainty radius: the 8 largest events at their peak day plus
  five known regions on 15 June.
- `meta.json`: coverage, thresholds, licence note.

**Key concept.** Separate *compute* from *serve*. The expensive steps run offline; the app only reads
precomputed aggregates. Aggregation is also a privacy and licensing win: the demo contains no per-aircraft
tracks, only hex statistics.

**What the data shows (candidates, not verified against outside sources).**
- Event 5: Strait of Hormuz / southern Persian Gulf, 16-21 June, 14 hexes, 3,580 aircraft, peak 38% degraded.
  This is the largest event and fits the regional escalation at that time.
- Event 23: Caucasus / eastern Black Sea, 19-22 June, 6 hexes with 100% degraded.
- Event 1: Gulf of Finland, 15-17 June.
- Location estimates: Black Sea (44.5 N, 37.0 E, radius 11 km) and Eastern Mediterranean (31.8 N, 35.0 E,
  radius 11 km) look tight; the Persian Gulf fit has a 119 km radius, meaning the data do not pin down a single
  source there. The app shows these radii, so wide circles are visible, not hidden.

**Read.** `src/gnssjam/build_demo.py`, `data/demo/meta.json`.

**Questions.**
1. Why ship precomputed aggregates instead of the raw data for a demo?
2. What does a 119 km uncertainty radius tell you about a location estimate?
3. Why mark events "confirmed by ML" instead of dropping the ones only the statistic found?

## Chunk 12: Streamlit demo app

**What it does.** `app/streamlit_app.py` is the demo: a world map of hotspot hexes (yellow/red), a day slider
(12-22 June 2025), outlined hexes for newly detected events, blue uncertainty circles around jammer estimates,
an event table (with "ML agrees") and a table of location estimates with their radii. A "How to read this, and limits" panel
states the caveats. It reads only `data/demo/`, so it starts in about a second. Run: `streamlit run app/streamlit_app.py`.

**Key concepts.**
- *Streamlit* re-runs the script top to bottom on every widget change; `st.cache_data` keeps file loading
  from repeating.
- *pydeck* draws the H3 hexagons directly from their ids (`H3HexagonLayer`) and the circles in metres, so
  a "95% radius in km" is shown at true scale.
- *Honest UI*: uncertainty is drawn, not hidden. A 119 km circle looks big, as it should.
- `tests/test_app.py` uses Streamlit's `AppTest` to run the app headlessly and fail on any exception.

**Read.** `app/streamlit_app.py`, `app/requirements.txt`, `tests/test_app.py`.

**Questions.**
1. Why does the app read precomputed parquet instead of running the detector itself?
2. Why are persistently jammed areas shown as hexes but not listed as "events"?
3. What would you add to make a 2-minute demo more convincing (think: a story for 15 vs 20 June)?

## Chunk 13: Deployment config and animated GIF

**What it does.** `make_gif.py` renders one frame per day (12-22 June 2025) over Europe, the Middle East and
the Caucasus into `docs/img/hotspots.gif` (0.37 MB, 11 frames): red/yellow hexes, white outlines for new
events, blue circles for jammer estimates. `.streamlit/config.toml` sets the dark theme and
`docs/DEPLOY.md` gives the free-hosting steps for Streamlit Community Cloud and Hugging Face Spaces.

**Key concept.** An animation shows what a static map cannot: **change over time**. Watching hexes near the
Gulf light up from 16 June is the "automatic detection of new events" story in 10 seconds. The GIF is small enough
for a README because it uses a 64-colour palette and only 11 frames.

**Not done by me.** Deployment itself needs your login on the host (I do not sign in or create accounts), so
the app is deploy-ready but not live. Do the 3 steps in `docs/DEPLOY.md` and add the URL to the README.

**Read.** `src/gnssjam/make_gif.py`, `docs/DEPLOY.md`, `.streamlit/config.toml`.

**Questions.**
1. Why is the faint grey layer in the GIF drawn, and what would the map look like without it?
2. What does the app need at runtime, and why does that keep deployment free and fast?
3. What would you check before sharing the live URL publicly?

## Chunk 14: README and diagram

**What it does.** The README now opens with the one-line pitch and the animated map, explains the idea, shows a
flow diagram (Mermaid, rendered by GitHub), a step-to-code table, results with numbers, an honest limitations
section, run instructions, and credits with the ODbL data licence.

**Key concept.** For founders and interviewers the README is the product page: pitch, picture, numbers,
then limits. Stating limits up front (no ground truth, uneven coverage, ML did not win) is what makes the
numbers credible. ODbL is a share-alike data licence: derived databases must credit the source and keep the licence.

**Read.** `README.md`.

**Questions.**
1. Which results in the README would you lead with in a 2-minute demo, and which limitation would you volunteer first?
2. What does ODbL require of the derived files in `data/demo/`?
3. Why is "ML did not beat the statistical baseline" a useful result to show?

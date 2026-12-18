# Build plan

<!-- Phase reports and "what I need to do" go here, newest first. -->

## Phase 2 done (17 December 2026)

**Built.**
- A1 labels: `data/labels/incidents.csv` (18 rows, each citing a source that was read), `controls.csv` (3 quiet regions), `src/gnssjam/labels.py` with schema checks. What each source says, and what could not be confirmed, is in `docs/LABELS.md`.
- A5 spoofing: `spoofing.py` (jumps, altitude against neighbours, clusters, rings, "confident but wrong"), `spoof_scan.py` (runs on all 11 days), `spoof_report.py`, a separate violet layer in the Streamlit app (`data/demo/spoofing.parquet`). `docs/SPOOFING.md`.
- A6 localisation: `locate_nls.py` (transition points, robust least squares, DBSCAN for several jammers, bootstrap region, calibration), `scripts/localisation_study.py`, `scripts/localise_real.py`. `docs/LOCALISATION.md` and `docs/LOCALISATION_LITERATURE.md`.
- A4 and A7 rerun with labels: `label_metrics.py`, `docs/VALIDATION.md`, `docs/SENSITIVITY.md`, `docs/DETECTOR_COMPARISON.md`.
- Guide chapters 06 to 12, 17 and 18, three new figures (threshold sweep, detector scoreboard, horizon circles). Every number on them is filled from the JSON outputs by `scripts/guide_data.py`. 68 tests pass.

**Key results.**
- Only 4 labels are dated and located inside 12 to 22 June 2025, all for the Gulf and Hormuz, and they cite ADS-B based maps. All detectors find all 4, so recall says little. Control false alarms do separate them: 0.046% for the statistical rule, 0.69% for a plain red threshold, 0.026% for the forest at equal alert count.
- Spoofing flags: 84 hexagon-days in the Baltic (around Kaliningrad), 39 in the Eastern Mediterranean (off Lebanon and northern Israel), 9 near Hormuz, 0 in the US and Iberia/France controls. This is consistent with where EASA and the EU states report spoofing. No dated, located spoofing event exists in the sources for these days, so it is not a validation.
- Localisation in simulation: median error 5.9 km for a strong jammer (old method 45.5 km), but 313 km when the jammer is weak unless the horizon share is fitted. Two jammers: 78 km. The 90% region held the truth in 22 of 24 trials. On the real Baltic day a single jammer fits badly (154 km residual) and the old method gave two answers far apart on two runs.

**Surprises.**
- The "465 incidents in India" figure from the upgrade message could not be traced to a primary text. It is one low-confidence row. The December 2025 Rajya Sabha reply has no counts.
- The first spoofing scan was dominated by test addresses (123456, 999999) and 'jumps' over 3,000 km that are two aircraft sharing an address. Both are now excluded.
- The altitude check fires far more in the US control than in any conflict region, so it is reported but not part of the suspected flag.
- The old localisation method is not repeatable on real data because its subsample changes with database row order.
- The Stanford NLLS paper was only read through section 2.3.2 and no EUROCONTROL document was opened. The transition-point method follows Schaefer et al. (read in full).
- Chunks 13 and 15 started earlier than their planned times, after the 21-minute gap was met.

**Read in the guide.** Chapters 06 to 12, 17, 18. Then `docs/LABELS.md`, `docs/VALIDATION.md`, `docs/SPOOFING.md`, `docs/LOCALISATION.md`.

**Start phase 3 with this sentence:** `Start phase 3.`
Run it in this same session, because `.prompts/gnss-upgrade.md` is in this session's folder and is not in git.

## Phase 1 done (17 December 2026)

**Built.** CI (ruff and pytest, Python 3.14), exact version pins, MIT licence, coverage states on every map and in
the app (A8), `scripts/backfill.py` with resume, a free-disk guard and `data/backfill_log.csv` (A2), regional
coverage check, threshold sensitivity (A4), Isolation Forest comparison (A7), and the field guide base:
`style.css`, `site.js`, `figures.js`, cover and chapters 00 to 05 with 7 interactive figures.

**Key results so far.** All on 11 days (12-22 June 2025), no labels yet, so no recall or false alarm numbers.
- Amritsar and Jammu have no ADS-B coverage at all (0 reports within 200 km on two days). Delhi is partly
  covered. The India case study can only say something about Delhi (`docs/INDIA_COVERAGE.md`).
- Sensitivity: the NACp cutoff and the minimum aircraft count change the results a lot, the z cutoff changes
  how many alerts there are, the baseline length hardly matters (`docs/SENSITIVITY.md`).
- The Isolation Forest flags places that are degraded every day (92% of its alerts), the statistical detector
  flags new rises. They share 132 of 940 alerts (`docs/DETECTOR_COMPARISON.md`).
- Backfill cost: about 3.4 GB download, 6 to 11 minutes and 21 to 24 MB kept per day.

**Surprises.**
- DuckDB grouped timestamps in the PC's time zone (IST), splitting every day in two. Fixed with
  `gnssjam.db.connect()` (UTC) and a regression test. All results and the docs were regenerated, so some
  published figures changed (for example 66 events became 56, 1,426 red hexes became 896).
- With a deliberately wrong model the localisation's 95% region held the truth 6 times in 10, not 10 in 10.
- Pacing slip: chapters 03 to 05 were written in chunk 7's commit instead of chunk 8. Chunk 8 added the real
  coverage figure, code excerpts copied from the repository and the browser checks.
- No code check was run on the Streamlit app after the last change to its hatch layer beyond ruff and pytest.

**Read in the guide.** Chapters 00 to 05 (`python -m http.server -d docs 8000`). Then `docs/SENSITIVITY.md` and
`docs/DETECTOR_COMPARISON.md`.

**Start phase 2 with this sentence:** `Start phase 2.`
Phase 2 should be started in this same session, because `.prompts/gnss-upgrade.md` is stored in this session's
folder (it is not in git). If you start a fresh session, paste the original upgrade message again first.

## Run the backfill (from your own PowerShell window)

It downloads about 3.4 GB per day and takes 6 to 11 minutes per day on this connection. The full list in
`scripts/backfill_days.txt` is 156 days: 16 to 28 hours and up to 500 GB of downloads, so trim the file if that
is too much. Stop with Ctrl+C at any time; run it again to continue. Keep the PC awake while it runs.

Use a normal folder (the session's copy of the repo may not be visible to your terminal):

```powershell
git clone https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B.git "$HOME\gnss-backfill"
cd "$HOME\gnss-backfill"
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -u scripts\backfill.py
```

Progress is printed in the window and logged to `data\backfill_log.csv`. Next time only the last line is
needed (after `cd "$HOME\gnss-backfill"` and `git pull`).

Project: GNSS jamming detection from ADS-B (NIC / NACp integrity fields).
Times are IST (Asia/Kolkata). Rule: the gap between the START of one chunk and the
START of the next is at least 17 minutes. Commits use the real clock time.

| # | Chunk | What gets built | Est. time | Planned start (IST) | Actual start | Status |
|---|-------|-----------------|-----------|---------------------|--------------|--------|
| 0 | Plan | This file, first commit | 3 min | 01:00 | 01:00 | Done |
| 1 | Data source research (Phase 0) | Compare ADS-B Exchange, OpenSky, others; pick primary + fallback; `docs/DATA_SOURCES.md` | 20 min | 01:05 | 01:02 | Done |
| 2 | Project scaffold (Phase 1a) | `src/` layout, `pyproject.toml`, `.gitignore`, README skeleton, config module | 20 min | 01:25 | 01:25 | Done |
| 3 | Download + parse one day (Phase 1b) | Downloader, parser to a clean table, Parquet output via DuckDB/Polars | 25 min | 01:50 | 01:50 | Done |
| 4 | Sanity checks + sample data (Phase 1c) | Sanity plots (NIC/NACp distributions, coverage), small sample Parquet committed | 25 min | 02:15 | 02:15 | Done |
| 5 | H3 hex aggregation (Phase 2a) | Bin into H3 res 4-5; per hex/day aircraft count and % degraded (gpsjam-style thresholds) | 25 min | 02:40 | 02:40 | Done |
| 6 | Baseline map + validation (Phase 2b) | pydeck/Folium map, screenshots in `docs/`, check Baltic / E. Med / Middle East | 30 min | 03:10 | 03:10 | Done |
| 7 | Noise filtering (Phase 3.1) | Separate faulty transponders (bad everywhere) from regional interference | 25 min | 03:40 | 03:40 | Done |
| 8 | Event detection, statistical (Phase 3.2a) | Per-hex time series, robust z-score / CUSUM baseline detector | 25 min | 04:05 | 04:05 | Done |
| 9 | Event detection, ML + comparison (Phase 3.2b) | Isolation Forest on hex features, honest comparison with the statistical baseline | 30 min | 04:35 | 04:35 | Done |
| 10 | Jammer localization (Phase 3.3) | Weighted centroid + altitude-onset geometry, uncertainty ellipse, stated assumptions | 30 min | 05:05 | 05:05 | Done |
| 11 | Demo dataset (Phase 4a) | Small pre-processed dataset for the app (hexes, events, jammer estimates) | 20 min | 05:35 | 05:35 | Done |
| 12 | Streamlit app (Phase 4b) | World map, date picker, hotspot hexes, events list, uncertainty circles | 30 min | 05:55 | 05:55 | Done |
| 13 | Deploy config + GIF (Phase 4c/5a) | Streamlit Cloud / HF Spaces config, animated GIF of the map | 25 min | 06:25 | 06:25 | Done (deploy needs your login, see docs/DEPLOY.md) |
| 14 | README + diagram (Phase 5b) | Pitch, how-it-works diagram, results, limitations, how to run, credits and licences | 25 min | 06:50 | 06:50 | Done |
| 15 | Final polish (Phase 5c) | Finish `docs/LEARNING.md`, write `docs/POST_DRAFT.md`, last checks | 20 min | 07:15 | 07:15 | Done |

## Rules
- Do only the chunk's work, 1-2 commits, push, update Status here.
- Each chunk appends to `docs/LEARNING.md`.
- Stop and ask if: sign-up/login/terms are needed, anything costs money, or a result looks wrong and cannot be resolved.
- If interrupted: read this file and continue from the first unfinished chunk.

## Validation & field guide upgrade

Full spec is kept privately in `.prompts/gnss-upgrade.md` (not in git). Three phases, one per session.
Times are IST. Gaps between chunk starts are at least 21 minutes. Phase 2 and 3 times are placeholders and
are recalculated when those sessions start.

| # | Phase | Start | What gets built | Files touched | What to study | Commits | Done |
|---|---|---|---|---|---|---|---|
| 1 | 1 | 2026-12-17 01:15 | This plan, `docs/DESIGN.md`, pinned versions, ruff + pytest CI, MIT licence | `docs/`, `pyproject.toml`, `requirements*.txt`, `.github/`, `LICENSE` | Why pin versions; what CI checks | 2 | [ ] |
| 2 | 1 | 2026-12-17 01:52 | Coverage states on every map: no coverage, too few aircraft, clean, degraded, suspected spoofing | `coverage.py`, `render.py`, `app/`, `make_gif.py`, tests | Why "no data" is not "clean" | 2 | [x] |
| 3 | 1 | 2026-12-17 02:34 | `scripts/backfill.py`: resumable streaming aggregation, disk guard, log, raw deletion | `extract.py`, `scripts/`, tests | What each per-day table holds and why raw files can be deleted | 2 | [x] |
| 4 | 1 | 2026-12-17 03:47 | Run backfill on 2 days, record size and time, India coverage, background command | `scripts/`, `docs/PLAN.md`, `docs/INDIA_COVERAGE.md` | How the sampling plan follows from the measurements | 1-2 | [x] |
| 5 | 1 | 2026-12-17 04:31 | Threshold sensitivity sweep and plots (no label metrics yet) | `sensitivity.py`, `docs/SENSITIVITY.md`, tests | Which outputs are stable and which swing | 2 | [x] |
| 6 | 1 | 2026-12-17 05:38 | Isolation Forest as a comparison: overlap and what the forest flags instead | `compare_ml.py`, `docs/DETECTOR_COMPARISON.md` | Why the simple detector held up | 1 | [x] |
| 7 | 1 | 2026-12-17 06:04 | Field guide base: `style.css`, `site.js`, `figures.js`, cover, chapters 00-02 | `docs/*.html`, `docs/assets/`, `scripts/guide_data.py` | Chapters 00-02 | 2-3 | [x] |
| 8 | 1 | 2026-12-17 07:13 | Field guide chapters 03-05, browser check at 1440px and 400px, phase 1 report | `docs/*.html`, `docs/assets/` | Chapters 03-05 | 2 | [x] |
| 9 | 2 | 2026-12-17 09:00 | Labelled incidents with verified sources, quiet control regions | `data/labels/`, `labels.py`, tests | Where each label comes from and how far to trust it | 2-3 | [x] |
| 10 | 2 | 2026-12-17 10:08 | Spoofing checks on synthetic tracks | `spoofing.py`, tests | Each check and its failure cases | 2 | [x] |
| 11 | 2 | 2026-12-17 11:14 | Spoofing layer on real data, check against documented reports | pipeline, app, `docs/` | What was and was not found | 2 | [x] |
| 12 | 2 | 2026-12-17 12:10 | Read the Stanford/EUROCONTROL work; transition-point least-squares fit | `locate_nls.py`, tests | Radio horizon and transition points | 2 | [x] |
| 13 | 2 | 2026-12-17 13:20 | Multiple jammers, bootstrap regions, calibration, method comparison | `locate_nls.py`, `docs/` | What a 90% region means | 2 | [x] |
| 14 | 2 | 2026-12-17 14:30 | Label metrics, rerun sensitivity and ML comparison, chapters 06-09 | `docs/` | Recall, false alarms, time to detect | 2-3 | [x] |
| 15 | 2 | 2026-12-17 15:40 | Chapters 10-12, 17, 18, phase 2 report | `docs/` | Chapters 06-12, 17, 18 | 2 | [x] |
| 16 | 3 | 2026-12-18 23:10 | Case studies: Baltic, Eastern Mediterranean / Hormuz | `case_studies.py`, `docs/` | What the sources say versus our data | 2 | [x] |
| 17 | 3 | 2026-12-18 23:37 | Case studies: Black Sea, India; trends and calendar heatmap | `trends.py`, `docs/` | Limits of aggregate labels | 2-3 | [x] |
| 18 | 3 | 2026-12-19 00:05 | Chapters 13-16 and 19 (written in chunks 16 and 17) | `docs/` | Those chapters | 2 | [x] |
| 19 | 3 | 2026-12-19 00:05 | Demo data, app with case-study picker, deploy steps, README | `app/`, `data/demo/`, `README.md`, `docs/DEPLOY.md` | The deploy steps | 3 | [x] |
| 20 | 3 | 2026-12-19 00:45 | Chapters 20 (limitations ledger), 21 (run everything), 22 (comparison with existing work); update chapter 00 | `docs/`, `scripts/guide_data.py` | Chapters 20 to 22 | 2 | [x] |
| 21 | 3 | 2026-12-19 01:10 | `tools/guide/build.py`, annotations, `source.html`, `questions.html`, glossary, CI `--check` | `tools/`, `docs/`, `.github/` | `questions.html` | 3 | [x] |
| 22 | 3 | 2026-12-19 02:00 | Final checks at 1440 and 400 px, CI, "Phase 3 done" and "What I need to do now" | `docs/PLAN.md` | PLAN.md top | 1-2 | [ ] |

## Decisions

- **Plan file location.** The spec says `PLAN.md`; the existing one is `docs/PLAN.md`, so it stays there.
- **What the backfill keeps.** Raw files are deleted, so the per-day tables already hold what phases 2 and 3
  need: per aircraft, hex and hour counts at every NACp cutoff (6-10), GNSS-minus-barometric altitude, integrity
  transition points and impossible jumps. One-minute positions are not kept.
- **The 11 existing days** are folded in from their one-minute tables (status `from_points`, no transitions or
  jumps) and are listed first in `scripts/backfill_days.txt` so a real backfill replaces them.
- **Measured backfill cost** (17 Dec 2026, this PC): 2025-11-05: 3,348 MB raw, 616 s, 21 MB kept.
  2025-06-12: 3,483 MB raw, 640 s, 24 MB kept. About 2.8 to 3.3 million rows of per-aircraft data per day.
- **Sampling plan.** 9-to-10-day contiguous blocks spread over January 2025 to October 2026 (about 1.6 days per
  week), plus the June 2025 and November 2025 incident blocks and one March 2024 block. Contiguous blocks keep
  the 7-day baseline valid, so no alternative baseline definition is needed for them; the first days of each
  block have a shorter baseline.
- **India.** No coverage at all around Amritsar/Jammu on the two days checked (`docs/INDIA_COVERAGE.md`), so only
  one India-period block is kept besides the Delhi one.
- **UTC fix (chunk 5).** DuckDB was truncating timestamps in the PC's local zone (IST), splitting each day in two
  and changing every published count. All queries now go through `gnssjam.db.connect()` (UTC), everything was
  regenerated and the docs corrected.
- **Sensitivity (A4).** Defaults kept. NACp cutoff and minimum aircraft are the sensitive ones
  (`docs/SENSITIVITY.md`). Recall and false alarm rates wait for the labels in phase 2.
- **Phase 2 schedule (17 Dec 2026).** Phase 2 started on 17 December, not 18 December as first planned, so chunks 9 to 15 were moved to 09:00-15:40 that day, with the same 21-minute minimum gap.
- **Labels (A1).** Only four dated and located labels exist inside the 12-22 June 2025 window, all for the Gulf and Hormuz, and they cite maps built from the same ADS-B source, so they are not independent. All other labels are aggregates. The 465 figure for Amritsar and Jammu could not be verified from a primary text and is low confidence. Details in `docs/LABELS.md`.
- **Spoofing (A5).** Altitude check is reported but left out of the suspected flag because it fired for 22,000 aircraft-hours in the US control. The spoofing map layer is built in chunk 14 from `spoofing.json` and the spoof_*.parquet files. Results in `docs/SPOOFING.md`.
- **Localisation sources (A6).** The Schaefer (ION GNSS+ 2023) paper was read in full. The Stanford NAVIGATION 2025 NLLS paper was read only through its section 2.3.2, so its results are not described. No EUROCONTROL document was opened. Details in `docs/LOCALISATION_LITERATURE.md`. The transition-point method follows Schaefer, and the Stanford power-model NLLS is not re-implemented.
- **Schedule (chunk 13).** Started 12:31 instead of 13:20: the 21-minute minimum gap since chunk 12 (12:10) was met. Later chunks keep their planned times unless the same applies.
- **Label metrics (A4, A7).** Recall is over 4 labels and not informative; false alarms in controls are. Guide chapters 06-09 are the next commit of chunk 14 and 10-12, 17, 18 follow in chunk 15.
- **Phase 3 schedule (18 Dec 2026, 23:05).** Rescheduled from the current time with at least 21 minutes between starts. The backfill was not run by the user, so `data/backfill_log.csv` still has only 12 days (11 June days plus 2025-11-05). Case studies and trends use the 12 to 22 June 2025 window and say so. 2025-11-05 stands alone, with no 7-day baseline.
- **Processed days (read from `data/backfill_log.csv` on 18 Dec 2026).** 12 to 22 June 2025 (11 consecutive days, from the earlier points tables) and 5 November 2025 (one day, full-resolution). Everything else between 1 June and 30 November 2025, 171 of 183 calendar days, is unsampled and therefore unknown. The 156-day plan in `scripts/backfill_days.txt` has not been run.
- **Baseline for sampled blocks (A2).** Default unchanged: the previous 7 calendar days that were processed, at least 3 valid. Added `baseline="processed"` in `detect_stat` (previous 7 processed days within 21 days). Tested on the 11 days: identical when days are consecutive; with 15 and 16 June removed the two modes flag 714 and 711 hex-days against 940 with all days, so the choice matters little and the missing days matter a lot. Tests in `tests/test_trends.py`.
- **App localisation layer (18 Dec 2026).** The Streamlit app now draws the transition-point estimates with their bootstrap 90% regions (`data/demo/localisation.parquet`) instead of the old likelihood estimates, because the old method was not repeatable on real data (459 km between two runs). `jammers.parquet` is still built but no longer read.
- **Case-study regions are ours.** Boxes in `region_coverage.REGIONS` are drawn for summaries only; sources name regions, they do not draw them.
- **Guide tooling.** `tools/guide/build.py` builds `docs/assets/source-data.js` from `tools/guide/annotations/*.txt` and, with `--check`, fails CI when notes are missing, an anchor moved, the data is stale, or a question points at code that is gone. Questions are written in `scripts/guide_questions.py` and generated into `docs/assets/questions-data.js` with numbers from `guide.json`. The annotation files were first generated from the code structure (docstrings plus hand-written notes for functions without one) and are now plain text to edit by hand.
- **Licence.** MIT for the code (owner name: the GitHub handle). Data from adsb.lol stays under ODbL 1.0. You can
  change the licence before anyone else reuses the code.
- **CI Python.** 3.14, the version used to build and test locally. Pinned versions were read from that environment.
- **Guide check in CI.** `tools/guide/build.py --check` is added in phase 3, when the script exists.

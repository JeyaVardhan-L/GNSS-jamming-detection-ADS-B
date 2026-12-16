# Build plan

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

# Contributing

Thanks for wanting to help. This project is a careful study of what ADS-B can and cannot show about GNSS interference, so the bar for a change is less "is it clever" and more "is it honest about what it shows". Small, well-tested PRs are the easiest to merge.

## Set up

```bash
git clone https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B.git
cd GNSS-jamming-detection-ADS-B
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

You do not need the 3 GB daily archives for most work: `data/sample/` and `data/demo/` are enough for the tests and the app.

## Before you open a PR

CI runs these three; please run them locally:

```bash
ruff check .
pytest -q
python tools/guide/build.py --check
```

- **Changed a file in `src/gnssjam/`, `scripts/` or `app/`?** The guide's annotated source reader covers every one of them. Run `python tools/guide/build.py` and, if it complains, edit the matching notes in `tools/guide/annotations/`.
- **Changed a number?** Numbers in the guide come from the JSON outputs through `scripts/guide_data.py`. Re-run it rather than editing HTML by hand, and update the README and the relevant `docs/*.md` in the same PR.
- **Added a result?** Say what it was tested on, what it was not tested on, and where it could be wrong. "Not validated" is a fine thing to write.

## Conventions

- Python 3.12+, ruff with the settings in `pyproject.toml` (line length 130).
- Days are UTC days. Large data never goes in git (`data/raw/`, `data/processed/`).
- One topic per PR, with a test when behaviour changes.
- Cite sources you actually read. A label in `data/labels/incidents.csv` needs a URL, a confidence and a note on whether the source is independent of ADS-B.
- Data derived from adsb.lol stays under ODbL 1.0; code is MIT.

## PR ideas

Ready-to-pick-up topics, grouped by size. Each one comes from a gap the project already documents. Open an issue first for the larger ones so we can agree on the approach.

### Good first PRs

| # | Topic | What to do |
|---|---|---|
| 1 | **Align `requires-python`** | `pyproject.toml` says `>=3.10`, but the pinned `pandas` and `numpy` need 3.12+. Make the metadata, README badge and docs agree, and add a CI matrix entry for the oldest supported version. |
| 2 | **Console entry points** | Add `[project.scripts]` so `gnssjam-parse 2025-06-15` works instead of `python -m gnssjam.parse`. Keep the `-m` forms working. |
| 3 | **pre-commit hooks** | Add a `.pre-commit-config.yaml` running ruff and `tools/guide/build.py --check`, and mention it here. |
| 4 | **Dev container or Dockerfile** | A reproducible environment for the app and tests (no raw data inside the image). |
| 5 | **Guide accessibility pass** | The guide was only checked in a Chromium browser. Test Firefox, Safari and a screen reader; fix contrast, focus order and missing `alt` / `aria` labels. |
| 6 | **Make the old localiser repeatable** | `locate.py` gives different answers on the same day because its subsample depends on database row order. Sort before sampling and add a test that two runs agree. |

### Medium

| # | Topic | What to do |
|---|---|---|
| 7 | **Run the backfill and refresh every number** | Run `scripts/backfill.py` over the 156 planned days, re-run the analyses in the order in `docs/PLAN.md`, and update README, docs and guide. Reword any sentence that only held for 12 days. |
| 8 | **New dated, located labels** | Add incidents with a date and a place inside the processed window, especially ones independent of ADS-B (NOTAMs, regulator bulletins, pilot reports) for the Baltic and the Black Sea. |
| 9 | **The 10 unexplained spoofing hexagon-days** | 7 near 14.4°N 98°E (Myanmar–Thailand border) and 3 in central Russia were flagged outside every named region and never investigated. Look at the tracks and write up what they are. |
| 10 | **Southern Alaska hotspots** | Eight of the 15 most persistent red hexagons are in southern Alaska, red on every processed day. Find out whether it is a receiver artefact, a fleet effect or real interference. |
| 11 | **Hour-scale events** | Detection works on whole UTC days. Add an hourly variant and show whether it finds short events the daily view misses, without raising control false alarms. |
| 12 | **Streamlit app: date and region deep links** | Let a URL open the app on a given day and case study (`?day=2025-06-18&view=hormuz`). |

### Research-sized

| # | Topic | What to do |
|---|---|---|
| 13 | **Terrain-aware radio horizon** | Localisation assumes line of sight with no terrain. Add a DEM-based horizon and measure the effect on simulated and Baltic estimates. |
| 14 | **Fit the horizon scale by default** | A weak jammer is 313 km off unless the horizon scale is fitted. Make fitting the default, or detect when it is needed, and re-check bootstrap calibration. |
| 15 | **Model error in the 90% region** | The bootstrap region ignores model error. Propose and test a wider region that still holds the truth about 90% of the time on simulations. |
| 16 | **Spoofing validation** | No dated spoofing label exists in the window. Find one, or build a synthetic benchmark that injects realistic spoofed tracks into real days. |
| 17 | **Isolation Forest features** | The forest mostly flags hexagons that are always degraded. Try features relative to each hexagon's own baseline and compare against the robust z-score on control false alarms. |

## Reporting issues

Use the issue templates: **bug report**, **feature or analysis idea**, or **new incident label**. For a suspected wrong number, include the command you ran, the day and the output you expected.

## Code of conduct

Be kind, assume good faith, and argue with evidence. Maintainers may close discussions that turn personal.

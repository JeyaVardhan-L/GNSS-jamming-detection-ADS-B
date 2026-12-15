# Learning log

Each chunk of the build adds a section here: what it does, the key concept, files to
read, and questions you should be able to answer.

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

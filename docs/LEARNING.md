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

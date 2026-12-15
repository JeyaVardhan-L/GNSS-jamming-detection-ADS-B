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

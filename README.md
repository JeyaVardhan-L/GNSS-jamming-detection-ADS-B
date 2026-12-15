# GNSS Jamming Detection using ADS-B

> Finding where satellite navigation (GPS, Galileo and others) is being jammed around the world, using signals broadcast by airplanes.

**Status: work in progress.** See [docs/PLAN.md](docs/PLAN.md) for the build plan and
[docs/LEARNING.md](docs/LEARNING.md) for the concepts behind each step.

## Idea
Aircraft broadcast ADS-B messages with navigation integrity fields (NIC, NACp). When many
aircraft in one area report degraded integrity at the same time, GNSS-band interference
is the likely cause. This project goes beyond a simple map with ML to filter noise,
detect new events automatically, and estimate where the jammer is, with uncertainty.

## Quick start
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
pytest
```

## Credits
- [GPSJAM](https://gpsjam.org) by John Wiseman pioneered this kind of map; this project reuses its idea and thresholds as a baseline.
- Data: see [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

*(Full README with results, diagram and limitations comes in the final chunks.)*

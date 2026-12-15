"""Paths and constants shared by the whole project.

GNSS / ADS-B background used by the constants below
---------------------------------------------------
* NACp (Navigation Accuracy Category - Position) is a 0-11 code for the estimated
  horizontal position accuracy an aircraft reports. 11 means < 3 m; 0 means unknown
  or worse than 10 nautical miles. A jammed GNSS receiver drops NACp sharply.
* NIC (Navigation Integrity Category) is a 0-11 code for the containment radius
  around the reported position. Low NIC = the aircraft cannot vouch for its position.
* ADS-B carries ONE value per aircraft per message. It says nothing about which
  constellation (GPS, Galileo, BeiDou, GLONASS) the receiver was using.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"              # downloads (git-ignored)
PROCESSED_DIR = DATA_DIR / "processed"  # full Parquet outputs (git-ignored)
SAMPLE_DIR = DATA_DIR / "sample"        # tiny files committed to git
DOCS_DIR = ROOT / "docs"

# An aircraft report counts as "degraded" when NACp is below this value.
# gpsjam-style: NACp < 8 means worse than ~0.05 NM (93 m) accuracy.
# Revisited in Phase 2 when the baseline is built.
DEGRADED_NACP_BELOW = 8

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

# --- Hex baseline (Phase 2) ---
H3_RESOLUTION = 4          # res 4 hexagons are ~22 km edge, ~1,800 km2 (gpsjam uses a similar size)
MIN_AIRCRAFT_PER_HEX = 5   # hexes with fewer aircraft are too noisy to colour (our choice)
# An aircraft counts as "degraded" in a hex if at least this share of its reports there
# had NACp < DEGRADED_NACP_BELOW. Requiring a share (not a single report) ignores one-off glitches.
MIN_BAD_SHARE = 0.5
# gpsjam-style colour classes by % degraded aircraft: <=2 green, 2-10 yellow, >10 red
YELLOW_PCT, RED_PCT = 2.0, 10.0

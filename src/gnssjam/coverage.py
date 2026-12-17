"""Map states: what we know about a hexagon, including "we know nothing".

A map that leaves empty areas blank or green says "no jamming here" when the truth is "nobody was listening".
Every map in this project uses these states:

    no_coverage  no aircraft with NACp were heard in the hexagon (hatched grey)
    too_few      some aircraft, but fewer than MIN_AIRCRAFT_PER_HEX: cannot judge (light grey)
    clean        enough aircraft, at most YELLOW_PCT % degraded (green)
    degraded     enough aircraft, more than YELLOW_PCT % degraded: possible jamming (yellow, red above RED_PCT)
    spoofing     suspected spoofing (violet). Computed by spoofing.py and spoof_scan.py; the app draws it as its own layer.
"""

import h3

from gnssjam.config import MIN_AIRCRAFT_PER_HEX, YELLOW_PCT

STATES = ("no_coverage", "too_few", "clean", "degraded", "spoofing")
LABELS = {
    "no_coverage": "No coverage (nobody heard anything)",
    "too_few": "Too few aircraft to judge",
    "clean": "Clean",
    "degraded": "Degraded accuracy (possible jamming)",
    "spoofing": "Suspected spoofing (separate layer, see docs/SPOOFING.md)",
}
# Hex colours as #rrggbb; "degraded" is split into two strengths when drawn.
COLOURS = {"no_coverage": "#3a3f46", "too_few": "#a9b0b8", "clean": "#2e8b57", "degraded": "#e0a81e",
           "degraded_high": "#d9483b", "spoofing": "#8e5bd0"}


def state(n_aircraft, pct_bad, spoofing=False, min_aircraft=MIN_AIRCRAFT_PER_HEX):
    """State of one hexagon in one time window. n_aircraft of 0 or None means nothing was heard."""
    if not n_aircraft:
        return "no_coverage"
    if spoofing:
        return "spoofing"
    if n_aircraft < min_aircraft:
        return "too_few"
    return "degraded" if pct_bad > YELLOW_PCT else "clean"


def compact(cells):
    """Lossless shrink of a set of same-resolution H3 cells: seven full children become their parent."""
    return list(h3.compact_cells(list(cells)))


def uncovered_cells(data_hexes, res=3):
    """Cells with no data at all, for hatching. Returned compacted (mixed resolutions).

    Done at res 3 (coarser than the data) to keep the list small: a res-3 cell counts as covered if any
    data hex falls inside it, so small gaps at coverage edges stay blank. Blank also means no coverage."""
    covered = set()
    for h in data_hexes:  # accepts mixed (compacted) resolutions
        if h3.get_resolution(h) >= res:
            covered.add(h3.cell_to_parent(h, res))
        else:
            covered.update(h3.cell_to_children(h, res))
    every = (c for base in h3.get_res0_cells() for c in h3.cell_to_children(base, res))
    return compact(c for c in every if c not in covered)


def hatch_segments(cell):
    """Three parallel lines inside a hexagon as [[lon, lat], [lon, lat]] pairs. Pentagons and cells
    crossing the antimeridian are skipped."""
    v = [(lon, lat) for lat, lon in h3.cell_to_boundary(cell)]
    if len(v) != 6 or max(x for x, _ in v) - min(x for x, _ in v) > 180:
        return []

    def mid(a, b):
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)

    return [[list(v[1]), list(v[5])], [list(mid(v[1], v[2])), list(mid(v[4], v[5]))], [list(v[2]), list(v[4])]]

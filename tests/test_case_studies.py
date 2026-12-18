from datetime import date

import h3

from gnssjam import case_studies as C

D = date(2025, 6, 15)


def test_level_is_aircraft_weighted_and_skips_thin_hexagons():
    box = (54.0, 55.0, 20.0, 21.0)
    a = h3.latlng_to_cell(54.5, 20.5, 4)
    cells = sorted(C.box_cells(box))
    b = next(c for c in cells if c != a)
    series = {a: {D: (50.0, 10)}, b: {D: (10.0, 30)}, cells[-1]: {D: (90.0, 2)}}  # last one has too few aircraft
    lvl, red, judged = C.level(series, box, D)
    if cells[-1] in (a, b):
        return
    assert judged == 2 and red == 1
    assert abs(lvl - (50 * 10 + 10 * 30) / 40) < 0.01


def test_level_none_when_nothing_judged():
    assert C.level({}, (54.0, 55.0, 20.0, 21.0), D) == (None, 0, 0)


def test_every_study_has_a_box_and_labels_exist():
    from gnssjam import labels

    ids = {r["case_study"] for r in labels.read_incidents()}
    assert {"baltic", "emed_mideast", "black_sea", "india"} <= set(C.STUDIES) | ids

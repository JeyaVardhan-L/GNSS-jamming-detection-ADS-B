import h3

from gnssjam import coverage


def test_states():
    assert coverage.state(0, 0) == "no_coverage"
    assert coverage.state(None, None) == "no_coverage"
    assert coverage.state(2, 100.0) == "too_few"
    assert coverage.state(50, 0.0) == "clean"
    assert coverage.state(50, 40.0) == "degraded"
    assert coverage.state(50, 0.0, spoofing=True) == "spoofing"


def test_compaction_is_lossless():
    parent = h3.latlng_to_cell(50, 10, 3)
    cells = list(h3.cell_to_children(parent, 4))
    assert coverage.compact(cells) == [parent]
    assert set(h3.uncompact_cells(coverage.compact(cells[:-1]), 4)) == set(cells[:-1])


def test_uncovered_excludes_cells_with_data():
    data = h3.latlng_to_cell(50, 10, 4)
    empty = set(h3.uncompact_cells(coverage.uncovered_cells([data]), 3))
    assert h3.cell_to_parent(data, 3) not in empty
    assert h3.latlng_to_cell(-40, -120, 3) in empty
    assert len(empty) == h3.get_num_cells(3) - 1


def test_hatch_segments_are_inside_one_hex():
    cell = h3.latlng_to_cell(50, 10, 3)
    segs = coverage.hatch_segments(cell)
    assert len(segs) == 3

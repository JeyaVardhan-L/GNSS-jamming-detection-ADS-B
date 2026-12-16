import h3
import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import region_coverage as rc


def test_day_coverage_shares_add_up(tmp_path):
    box = (50.0, 52.0, 10.0, 12.0)
    cells = sorted(rc.box_cells(box))
    rows = [(cells[0], f"a{i}", 3) for i in range(6)] + [(cells[1], "a0", 1)]
    rows.append((h3.latlng_to_cell(0, 0, 4), "far", 9))  # outside the box, ignored
    pq.write_table(pa.table({"hex": [r[0] for r in rows], "icao": [r[1] for r in rows], "n": [r[2] for r in rows]}),
                   tmp_path / "ac_hex_hour.parquet")
    c = rc.day_coverage(tmp_path, box)
    assert c["hexes"] == len(cells) and c["reports"] == 19
    assert round(c["no_coverage_pct"] + c["too_few_pct"] + c["judged_pct"]) == 100
    assert c["judged_pct"] == round(100 / len(cells), 1)

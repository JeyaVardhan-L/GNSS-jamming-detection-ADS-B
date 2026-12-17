import h3

from gnssjam import sensitivity as s


def test_jaccard():
    assert s.jaccard([1, 2], [1, 2]) == 1.0
    assert s.jaccard([1, 2], [2, 3]) == 1 / 3
    assert s.jaccard([], []) == 1.0


def test_thresholds_change_the_hex_table_as_expected():
    con = s.db.connect()
    con.execute("create table ac (day date, hex varchar, icao varchar, n int, b6 int, b7 int, b8 int, b9 int, b10 int)")
    h = h3.latlng_to_cell(56.0, 20.0, 4)
    # ten aircraft: each has 10 reports, 4 of them below NACp 8, all of them below NACp 10
    for i in range(10):
        con.execute(f"insert into ac values (date '2025-06-15', '{h}', 'a{i}', 10, 0, 1, 4, 6, 10)")
    d = next(iter(s.hex_days(con, 8, 0.3)[h].values()))
    assert d == (100.0, 10)
    assert next(iter(s.hex_days(con, 8, 0.5)[h].values())) == (0.0, 10)
    assert next(iter(s.hex_days(con, 10, 0.7)[h].values())) == (100.0, 10)


def test_hotspots_need_enough_aircraft():
    series = {"a": {1: (50.0, 10), 2: (60.0, 10)}, "b": {1: (100.0, 2)}, "c": {1: (20.0, 10)}}
    assert s.hotspots(series, 5) == ["a", "c"]

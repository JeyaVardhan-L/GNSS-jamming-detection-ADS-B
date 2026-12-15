import gzip
import json

from gnssjam.parse import parse_trace


def _file(trace):
    d = {"icao": "abc123", "timestamp": 1_749_945_600.0, "trace": trace}
    return gzip.compress(json.dumps(d).encode())


def test_integrity_fields_carry_forward_and_downsample():
    det = {"nic": 8, "nac_p": 9, "version": 2}
    trace = [
        [10.0, 50.0, 10.0, 30000, 400, 90, 0, 0, det, "adsb_icao", 30050],
        [20.0, 50.1, 10.1, 30000, 400, 90, 0, 0, None, "adsb_icao", 30050],  # same minute: dropped
        [75.0, 50.2, 10.2, 30000, 400, 90, 0, 0, None, "adsb_icao", 30050],  # next minute: kept
    ]
    rows = parse_trace(_file(trace))
    assert len(rows) == 2
    assert rows[1][8] == 8 and rows[1][9] == 9  # nic, nac_p carried forward


def test_ground_flag_and_missing_integrity():
    trace = [[5.0, 50.0, 10.0, "ground", 0, 0, 0, 0, {"version": 0}, "adsb_icao"]]
    row = parse_trace(_file(trace))[0]
    assert row[4] is None and row[7] is True  # alt null, on_ground
    assert row[8] is None and row[9] is None  # no nic / nac_p reported


def test_day_window_and_invalid_codes():
    trace = [
        [-100.0, 50.0, 10.0, 30000, 400, 90, 0, 0, {"nic": 8, "nac_p": 12}, "adsb_icao"],  # before day
        [100.0, 50.1, 10.1, 30000, 400, 90, 0, 0, None, "adsb_icao"],
    ]
    rows = parse_trace(_file(trace), t_min=1_749_945_600, t_max=1_749_945_600 + 86400)
    assert len(rows) == 1
    assert rows[0][9] is None  # nac_p 12 is invalid -> null

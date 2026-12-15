from gnssjam.hexbin import classify


def test_gpsjam_style_classes():
    assert classify(0.0, 50) == "green"
    assert classify(5.0, 50) == "yellow"
    assert classify(30.0, 50) == "red"
    assert classify(100.0, 2) == "unknown"  # too few aircraft to trust

from gnssjam import demo_extras as D


def test_localisation_rows_flatten_every_cluster():
    cs = {"studies": {"s": {"boxes": {"b": {"localisation": [
        {"day": "2025-06-12", "clusters": [{"lat": 1.0, "lon": 2.0, "radius90_km": 5.0, "inliers": 9, "rms_km": 3.0, "inside_box": True},
                                           {"lat": 1.5, "lon": 2.5, "radius90_km": None, "inliers": 7, "rms_km": 4.0, "inside_box": False}]},
        {"day": "2025-11-05", "clusters": []}]}}}}}
    rows = D.localisation_rows(cs)
    assert len(rows) == 2 and set(rows[0]) == set(D.LOC_COLUMNS)
    assert rows[1]["radius90_km"] is None


def test_sources_keep_citation_fields():
    from gnssjam import labels

    out = D.sources(labels.read_incidents())
    assert len(out) == 18 and all(r["source_url"] and r["confidence"] for r in out)

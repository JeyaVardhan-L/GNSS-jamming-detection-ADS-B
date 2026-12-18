"""Small files for the app's case-study picker, built from the analysis outputs (data/demo/, committed to git).

  case_studies.json    per case study and box: bounds, degraded share, coverage, spoofing flags per day, events
  localisation.parquet one row per estimated cluster: study, box, day, lat, lon, radius90_km, inliers, rms_km
  validation.json      the per-incident table, control false alarms and detector comparison
  sources.json         the labelled incidents (id, title, url, confidence, granularity, dates) shown beside each study
  meta.json            gains the case-study days

Inputs are docs/assets/data/case_studies.json and validation.json (python -m gnssjam.case_studies, gnssjam.label_metrics)
and data/labels/incidents.csv. The total is a few tens of kilobytes.

Usage:  python -m gnssjam.demo_extras
"""

import json

import pyarrow as pa
import pyarrow.parquet as pq

from gnssjam import labels
from gnssjam.config import DATA_DIR, DOCS_DIR

DEMO = DATA_DIR / "demo"
SRC = DOCS_DIR / "assets" / "data"
LOC_COLUMNS = ["study", "box", "day", "lat", "lon", "radius90_km", "inliers", "rms_km", "inside_box"]


def localisation_rows(cs: dict) -> list:
    rows = []
    for study, st in cs["studies"].items():
        for box, b in st["boxes"].items():
            for loc in b["localisation"]:
                for c in loc["clusters"]:
                    rows.append({"study": study, "box": box, "day": loc["day"], "lat": c["lat"], "lon": c["lon"],
                                 "radius90_km": c["radius90_km"], "inliers": c["inliers"], "rms_km": c["rms_km"],
                                 "inside_box": c["inside_box"]})
    return rows


def sources(rows: list) -> list:
    keep = ("id", "case_study", "type", "source_title", "source_url", "source_type", "confidence", "granularity", "notes")
    return [{**{k: r[k] for k in keep}, "start": r["start"].isoformat() if r["start"] else "",
             "end": r["end"].isoformat() if r["end"] else ""} for r in rows]


def main():
    DEMO.mkdir(parents=True, exist_ok=True)
    cs = json.loads((SRC / "case_studies.json").read_text(encoding="utf-8"))
    (DEMO / "case_studies.json").write_text(json.dumps(cs, separators=(",", ":")), encoding="utf-8", newline="\n")
    (DEMO / "validation.json").write_text((SRC / "validation.json").read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    (DEMO / "sources.json").write_text(json.dumps(sources(labels.read_incidents()), indent=1), encoding="utf-8", newline="\n")
    rows = localisation_rows(cs)
    cols = {c: [r[c] for r in rows] for c in LOC_COLUMNS}
    pq.write_table(pa.table(cols), DEMO / "localisation.parquet", compression="zstd")
    meta_path = DEMO / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["case_study_days"] = cs["days"]
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8", newline="\n")
    for p in sorted(DEMO.iterdir()):
        print(f"{p.name:22s} {p.stat().st_size / 1e3:7.1f} kB")


if __name__ == "__main__":
    main()

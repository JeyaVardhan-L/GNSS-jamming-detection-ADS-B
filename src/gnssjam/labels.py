"""Labelled incidents and control regions, with schema checks.

data/labels/incidents.csv holds publicly documented GNSS interference reports. Every row cites a source that was
read in full for this project (see docs/LABELS.md for what each says and what could not be confirmed).

Two kinds of label are kept apart on purpose:
    "dated+located event"  a source gives a date and a place. Used for recall and time-to-detect.
    "aggregate report"     a period and a region, or counts without per-incident dates (Indian replies, EASA, Council).
                           Used for context and region-level comparison only, never as recall or false-alarm truth.
"""

import csv
import math
from datetime import date
from pathlib import Path

from gnssjam.config import ROOT

LABEL_DIR = ROOT / "data" / "labels"
COLUMNS = ["id", "case_study", "region_kind", "lat", "lon", "radius_km", "lat_min", "lat_max", "lon_min", "lon_max", "start",
           "end", "type", "source_url", "source_title", "source_type", "confidence", "granularity", "notes"]
CASE_STUDIES = {"baltic", "emed_mideast", "black_sea", "india", "other"}
TYPES = {"jamming", "spoofing", "both", "unknown"}
SOURCE_TYPES = {"regulator", "parliament", "paper", "news", "ais_report", "advisory", "government"}
CONFIDENCE = {"high", "medium", "low"}
GRANULARITY = {"dated+located event", "aggregate report"}
CONTROL_COLUMNS = ["id", "name", "lat_min", "lat_max", "lon_min", "lon_max", "start", "end", "basis"]


def _date(s: str):
    return date.fromisoformat(s) if s else None


def _float(s: str):
    return float(s) if s != "" else None


def read_incidents(path: Path = LABEL_DIR / "incidents.csv") -> list:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"incidents.csv columns are {reader.fieldnames}, expected {COLUMNS}")
        rows = list(reader)
    for r in rows:
        for k in ("lat", "lon", "radius_km", "lat_min", "lat_max", "lon_min", "lon_max"):
            r[k] = _float(r[k])
        r["start"], r["end"] = _date(r["start"]), _date(r["end"])
    return rows


def problems(rows: list) -> list:
    """Every schema violation as a readable string; empty means the file is valid."""
    out, seen = [], set()
    for r in rows:
        i = r["id"]
        if not i or i in seen:
            out.append(f"{i!r}: id missing or duplicated")
        seen.add(i)
        for field, allowed in (("case_study", CASE_STUDIES), ("type", TYPES), ("source_type", SOURCE_TYPES),
                               ("confidence", CONFIDENCE), ("granularity", GRANULARITY)):
            if r[field] not in allowed:
                out.append(f"{i}: {field}={r[field]!r} not in {sorted(allowed)}")
        if not r["source_url"].startswith("https://") or not r["source_title"]:
            out.append(f"{i}: every row needs a source URL (https) and title")
        if r["region_kind"] == "circle":
            if None in (r["lat"], r["lon"], r["radius_km"]):
                out.append(f"{i}: circle needs lat, lon, radius_km")
        elif r["region_kind"] == "bbox":
            if None in (r["lat_min"], r["lat_max"], r["lon_min"], r["lon_max"]) or r["lat_min"] >= r["lat_max"] or r["lon_min"] >= r["lon_max"]:
                out.append(f"{i}: bbox needs lat_min < lat_max and lon_min < lon_max")
        else:
            out.append(f"{i}: region_kind must be circle or bbox")
        if r["end"] is None:
            out.append(f"{i}: end date is required")
        if r["start"] and r["end"] and r["start"] > r["end"]:
            out.append(f"{i}: start after end")
        if r["granularity"] == "dated+located event" and r["end"] and (not r["start"] or (r["end"] - r["start"]).days > 31):
            out.append(f"{i}: a dated event needs a start date and a short period")
        if r["case_study"] == "india" and r["granularity"] != "aggregate report":
            out.append(f"{i}: Indian sources give aggregates, so granularity must be 'aggregate report'")
        if r["granularity"] == "aggregate report" and r["confidence"] == "high" and r["case_study"] == "india":
            out.append(f"{i}: Indian aggregate labels are at most medium confidence")
    return out


def read_controls(path: Path = LABEL_DIR / "controls.csv") -> list:
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != CONTROL_COLUMNS:
            raise ValueError(f"controls.csv columns are {reader.fieldnames}")
        rows = list(reader)
    for r in rows:
        for k in ("lat_min", "lat_max", "lon_min", "lon_max"):
            r[k] = float(r[k])
        r["start"], r["end"] = _date(r["start"]), _date(r["end"])
    return rows


def km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def contains(row: dict, lat: float, lon: float) -> bool:
    """Is a point inside the label's region?"""
    if row["region_kind"] == "circle":
        return km(row["lat"], row["lon"], lat, lon) <= row["radius_km"]
    return row["lat_min"] <= lat <= row["lat_max"] and row["lon_min"] <= lon <= row["lon_max"]


def active_on(row: dict, day: date) -> bool:
    return row["start"] is not None and row["start"] <= day <= row["end"]


def classify(rows: list, days: list) -> dict:
    """Split labels by how far they can be used against the processed days.

    scored        dated+located, with every day or part of the period inside the processed days
    context       aggregate reports overlapping the processed days (region-level comparison only)
    outside       no overlap with the processed days, or start date unknown
    """
    have = set(days)
    out = {"scored": [], "context": [], "outside": []}
    for r in rows:
        overlap = r["start"] is not None and any(r["start"] <= d <= r["end"] for d in have)
        key = "outside" if not overlap else "scored" if r["granularity"] == "dated+located event" else "context"
        out[key].append(r["id"])
    return out

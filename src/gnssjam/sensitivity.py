"""How much do the results depend on the thresholds?

Sweeps one threshold at a time around the defaults, plus a small joint grid, on the per-day tables, and
records how the outputs move. Stability is measured against the default run. Recall and false alarm rate are measured against the
labels in data/labels (4 dated Gulf labels, 3 control regions), which is a small test: see docs/LABELS.md.

Outputs per setting, globally and per region:
    flagged     hex-days flagged by the statistical detector
    events      merged events with at least 3 hexes
    red         hex-days with more than RED_PCT % degraded aircraft
    jaccard     overlap of the 100 worst persistent hotspots with the default run (1 = identical)

Faulty-transponder verdicts are kept fixed at their default-threshold values.

Usage:  python -m gnssjam.sensitivity       (writes docs/assets/data/sensitivity.json and docs/img/sensitivity.png)
"""

import json
from collections import defaultdict
from datetime import date

import h3

from gnssjam import db, detect_stat, label_metrics
from gnssjam.backfill import DAYS_DIR
from gnssjam.config import (
    DEGRADED_NACP_BELOW,
    DOCS_DIR,
    MIN_AIRCRAFT_PER_HEX,
    MIN_BAD_SHARE,
    PROCESSED_DIR,
    RED_PCT,
)
from gnssjam.region_coverage import REGIONS

DEFAULTS = {"nacp_below": DEGRADED_NACP_BELOW, "bad_share": MIN_BAD_SHARE, "min_aircraft": MIN_AIRCRAFT_PER_HEX,
            "z_min": detect_stat.Z_MIN, "window": detect_stat.WINDOW}
SWEEPS = {
    "nacp_below": [6, 7, 8, 9, 10],
    "bad_share": [0.3, 0.4, 0.5, 0.6, 0.7],
    "min_aircraft": [3, 5, 8, 12, 20],
    "z_min": [2.5, 3.0, 4.0, 5.0, 6.0],
    "window": [3, 5, 7, 10, 14],
}
JOINT = [{"nacp_below": k, "z_min": z} for k in (7, 8, 9) for z in (3.0, 4.0, 5.0)]
TOP_HOTSPOTS = 100
BOXES = {k: v for k, v in REGIONS.items() if k != "Germany (comparison)"}


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0


def load(days):
    """One row per (day, hex, aircraft) with report counts below each NACp cutoff, faulty aircraft removed."""
    con = db.connect()
    con.execute("create table ac (day date, hex varchar, icao varchar, n int, b6 int, b7 int, b8 int, b9 int, b10 int)")
    for d in days:
        src = (DAYS_DIR / d.isoformat() / "ac_hex_hour.parquet").as_posix()
        verdicts = PROCESSED_DIR / f"aircraft_{d:%Y-%m-%d}.parquet"
        where = (f"where icao not in (select icao from read_parquet('{verdicts.as_posix()}') where verdict = 'faulty')"
                 if verdicts.exists() else "")
        con.execute(f"insert into ac select date '{d}', hex, icao, sum(n), sum(b6), sum(b7), sum(b8), sum(b9), sum(b10) "
                    f"from read_parquet('{src}') {where} group by hex, icao")
    return con


def hex_days(con, nacp_below, bad_share):
    """{hex: {day: (pct_bad, n_aircraft)}} for the given thresholds."""
    series = defaultdict(dict)
    rows = con.execute(
        f"select day, hex, 100.0 * sum((b{nacp_below} >= {bad_share} * n)::int) / count(*), count(*) from ac group by 1, 2"
    ).fetchall()
    for d, h, pct, n in rows:
        series[h][d] = (pct, n)
    return series


def hotspots(series, min_aircraft, top=TOP_HOTSPOTS):
    """The hexes that are red on the most days; ties broken by mean degraded share, then id."""
    score = []
    for h, days in series.items():
        vals = [p for p, n in days.values() if n >= min_aircraft]
        red = sum(p > RED_PCT for p in vals)
        if red:
            score.append((-red, -sum(vals) / len(vals), h))
    return [h for *_, h in sorted(score)[:top]]


def region_of(h, boxes=BOXES):
    lat, lon = h3.cell_to_latlng(h)
    return [name for name, (a, b, c, d) in boxes.items() if a <= lat <= b and c <= lon <= d]


def evaluate(series, params):
    """All outputs for one setting: {'all': {...}, region: {...}}."""
    flags = detect_stat.flag_hex_days(series, window=params["window"], z_min=params["z_min"],
                                      min_aircraft=params["min_aircraft"])
    pos = {h: h3.cell_to_latlng(h) for h in {f["hex"] for f in flags}}
    events = [e for e in detect_stat.group_events(flags, pos) if e["n_hexes"] >= 3]
    red = [h for h, days in series.items() for p, n in days.values() if n >= params["min_aircraft"] and p > RED_PCT]
    lab = label_metrics.score({(f["hex"], f["day"]) for f in flags}, series, label_metrics.window_days(),
                              min_aircraft=params["min_aircraft"])
    out = {"all": {"flagged": len(flags), "events": len(events), "red": len(red),
                   "hotspots": hotspots(series, params["min_aircraft"]),
                   "labels": {"recall": lab["recall"], "n_scored": lab["n_scored"],
                              "control_false_alarm_rate": lab["control_false_alarm_rate"],
                              "control_flagged": lab["control_flagged"]}}}
    for name, box in BOXES.items():
        inside = {h: d for h, d in series.items() if name in region_of(h, {name: box})}
        out[name] = {
            "flagged": sum(name in region_of(f["hex"], {name: box}) for f in flags),
            "events": sum(any(name in region_of(h, {name: box}) for h in e["hexes"]) for e in events),
            "red": sum(name in region_of(h, {name: box}) for h in red),
            "hotspots": hotspots(inside, params["min_aircraft"], top=20),
        }
    return out


def run(days=None):
    days = days or [date(2025, 6, 12 + i) for i in range(11)]
    con = load(days)
    cache, series_cache = {}, {}

    def result(params):
        key = tuple(sorted(params.items()))
        if key not in cache:
            sk = (params["nacp_below"], params["bad_share"])
            if sk not in series_cache:
                series_cache[sk] = hex_days(con, *sk)
            cache[key] = evaluate(series_cache[sk], params)
        return cache[key]

    base = result(DEFAULTS)

    def summary(params):
        res = result(params)
        out = {}
        for region, r in res.items():
            out[region] = {k: r[k] for k in ("flagged", "events", "red")}
            out[region]["jaccard"] = round(jaccard(r["hotspots"], base[region]["hotspots"]), 3)
            if "labels" in r:
                out[region]["labels"] = r["labels"]
        return out

    sweeps = {name: [{"value": v, **{"results": summary({**DEFAULTS, name: v})}} for v in values]
              for name, values in SWEEPS.items()}
    joint = [{"params": j, "results": summary({**DEFAULTS, **j})} for j in JOINT]
    return {"days": [days[0].isoformat(), days[-1].isoformat()], "defaults": DEFAULTS, "sweeps": sweeps,
            "joint": joint, "note": "Recall is over the 4 dated+located Gulf labels inside the window; false alarms are over three control regions. See docs/LABELS.md for what these can and cannot show."}


LABEL = {"nacp_below": "NACp cutoff", "bad_share": "share of reports", "min_aircraft": "min aircraft",
         "z_min": "z cutoff", "window": "baseline days"}


def plot(data, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(len(SWEEPS), 3, figsize=(12, 13))
    for row, (name, points) in zip(axes, data["sweeps"].items()):
        x = [p["value"] for p in points]
        for ax, metric, title in zip(row, ("flagged", "events", "jaccard"),
                                     ("flagged hex-days", "events (3+ hexes)", "hotspot overlap with default")):
            ax.plot(x, [p["results"]["all"][metric] for p in points], "o-", color="#2b4cf2")
            ax.axvline(data["defaults"][name], color="#8a8a92", ls=":", lw=1)
            ax.set_title(f"{title} vs {LABEL[name]}", fontsize=9)
            ax.set_ylim(0, 1.05 if metric == "jaccard" else None)
    fig.suptitle(f"Threshold sensitivity, {data['days'][0]} to {data['days'][1]} (dotted line = default)")
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


def markdown(data):
    lines = []
    for name, points in data["sweeps"].items():
        lines += [f"\n### {LABEL[name]}\n", "| Value | Flagged hex-days | Events (3+ hexes) | Red hex-days | Hotspot overlap |",
                  "|---|---|---|---|---|"]
        for p in points:
            r = p["results"]["all"]
            mark = " (default)" if p["value"] == data["defaults"][name] else ""
            lines.append(f"| {p['value']}{mark} | {r['flagged']:,} | {r['events']} | {r['red']:,} | {r['jaccard']:.2f} |")
    lines += ["\n### Against labels (4 dated Gulf labels, 3 quiet control regions)\n",
              "| Setting | Recall | Control false alarm rate | Control flagged hex-days |", "|---|---|---|---|"]
    for name, points in data["sweeps"].items():
        for p in points:
            L = p["results"]["all"]["labels"]
            mark = " (default)" if p["value"] == data["defaults"][name] else ""
            lines.append(f"| {LABEL[name]} = {p['value']}{mark} | {L['recall']:.2f} | {100 * L['control_false_alarm_rate']:.3f}% | {L['control_flagged']} |")
    lines += ["\n### Joint grid (NACp cutoff x z cutoff)\n", "| NACp | z | Flagged | Events | Red | Overlap |",
              "|---|---|---|---|---|---|"]
    for p in data["joint"]:
        r = p["results"]["all"]
        lines.append(f"| {p['params']['nacp_below']} | {p['params']['z_min']} | {r['flagged']:,} | {r['events']} | "
                     f"{r['red']:,} | {r['jaccard']:.2f} |")
    lines += ["\n### By region at the default NACp cutoff and its neighbours (flagged hex-days / hotspot overlap)\n",
              "| Region | NACp 7 | NACp 8 | NACp 9 | z 3 | z 5 |", "|---|---|---|---|---|---|"]

    def cell(sweep, value, region):
        r = next(p for p in data["sweeps"][sweep] if p["value"] == value)["results"][region]
        return f"{r['flagged']} / {r['jaccard']:.2f}"

    for region in BOXES:
        lines.append(f"| {region} | " + " | ".join(
            [cell("nacp_below", k, region) for k in (7, 8, 9)] + [cell("z_min", z, region) for z in (3.0, 5.0)]) + " |")
    return "\n".join(lines) + "\n"


def main():
    data = run()
    out = DOCS_DIR / "assets" / "data" / "sensitivity.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1), newline="\n")
    plot(data, DOCS_DIR / "img" / "sensitivity.png")
    doc = DOCS_DIR / "SENSITIVITY.md"
    marker = "<!-- generated: tables -->"
    head = doc.read_text(encoding="utf-8").split(marker)[0] if doc.exists() else "# Threshold sensitivity\n\n"
    doc.write_text(head + marker + "\n" + markdown(data), encoding="utf-8", newline="\n")
    print(markdown(data))


if __name__ == "__main__":
    main()

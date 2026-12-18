"""Compute every number the field guide shows, and write it into the pages.

Writes docs/assets/data/guide.json and map.json from the pipeline's outputs, then fills every
<span data-n="key">...</span> in docs/*.html with the matching value. Pages therefore never hold a
hand-typed result, and they read correctly without JavaScript.

    python scripts/guide_data.py            # recompute from data/processed, then fill the pages
    python scripts/guide_data.py --fill     # only fill the pages from the committed guide.json
"""

import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DOCS = ROOT / "docs"
DATA = DOCS / "assets" / "data"
PROCESSED = ROOT / "data" / "processed"
DAY = "2025-06-15"
SPAN = re.compile(r'(<span data-n="([a-z0-9_]+)">)(.*?)(</span>)', re.S)
CODE = re.compile(r'(<pre data-code="([^"|]+)\|([^"|]+)\|(\d+)"><code>)(.*?)(</code></pre>)', re.S)


def excerpt(path: str, anchor: str, n: int) -> str:
    """n lines of a repository file, starting at the first line that contains anchor, HTML-escaped."""
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if anchor in line)
    return html.escape("\n".join(lines[start:start + n]), quote=False)


def fill(page: str, numbers: dict) -> str:
    """Put numbers[key] inside every <span data-n="key"> and real code inside every <pre data-code>."""
    page = SPAN.sub(lambda m: m[1] + str(numbers[m[2]]) + m[4], page)
    return CODE.sub(lambda m: m[1] + excerpt(m[2], m[3], int(m[4])) + m[6], page)


def pretty_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def compute() -> tuple[dict, dict]:
    """Returns (guide.json content, map.json content). Needs data/processed."""
    import h3

    from gnssjam import db
    from gnssjam.config import DEGRADED_NACP_BELOW, MIN_AIRCRAFT_PER_HEX, MIN_BAD_SHARE, RED_PCT, YELLOW_PCT
    from gnssjam.render import CONTROLS, REGIONS

    con = db.connect()

    def q(sql):
        return con.execute(sql).fetchall()

    reports = f"'{(PROCESSED / f'adsb_{DAY}.parquet').as_posix()}'"
    rows, aircraft = q(f"select count(*), count(distinct icao) from {reports}")[0]
    nacp = q(f"select nac_p, count(*) from {reports} where not on_ground and nac_p is not null group by 1")
    total = sum(n for _, n in nacp)

    def hexes(name):
        return q(f"select lat, lon, n_aircraft, pct_bad from '{(PROCESSED / name).as_posix()}'")

    raw, clean = hexes(f"hex_day_{DAY}.parquet"), hexes(f"hex_day_clean_{DAY}.parquet")

    def red(cells, box=None):
        sel = [p for la, lo, n, p in cells if n >= MIN_AIRCRAFT_PER_HEX
               and (box is None or (box[0] <= lo <= box[2] and box[1] <= la <= box[3]))]
        return sum(p > RED_PCT for p in sel), len(sel)

    verdicts = dict(q(f"select verdict, count(*) from '{(PROCESSED / f'aircraft_{DAY}.parquet').as_posix()}' group by 1"))
    events = json.loads(json.dumps(q(f"""select start, "end", n_hexes, peak_pct, aircraft, confirmed_by_ml
        from '{(ROOT / 'data' / 'demo' / 'events.parquet').as_posix()}' order by n_hexes desc, aircraft desc"""), default=str))
    meta = json.loads((ROOT / "data" / "demo" / "meta.json").read_text())
    cov = json.loads((DATA / "region_coverage.json").read_text())["days"]
    cmp = json.loads((DATA / "compare_ml.json").read_text())
    sens = json.loads((DATA / "sensitivity.json").read_text())
    val = json.loads((DATA / "validation.json").read_text(encoding="utf-8"))
    spoof = json.loads((DATA / "spoofing.json").read_text(encoding="utf-8"))
    loc = json.loads((DATA / "localisation.json").read_text(encoding="utf-8"))
    det = val["detectors"]
    cs = json.loads((DATA / "case_studies.json").read_text(encoding="utf-8"))

    def cs_box(study, box):
        return cs["studies"][study]["boxes"][box]

    def cs_vals(study, box, lo="2025-06-12", hi="2025-06-22", key="degraded_pct"):
        return [v[key] for d, v in cs_box(study, box)["per_day"].items() if lo <= d <= hi and v[key] is not None]

    def cs_mean(study, box, lo, hi, key="degraded_pct"):
        v = cs_vals(study, box, lo, hi, key)
        return sum(v) / len(v)

    led = json.loads((DATA / "ledger.json").read_text(encoding="utf-8"))["items"]
    tr = json.loads((DATA / "trends.json").read_text(encoding="utf-8"))
    real = json.loads((DATA / "localisation_real.json").read_text(encoding="utf-8"))

    def pct(x, d=3):
        return f"{100 * x:.{d}f}%"

    def sw(name, value, key="control_false_alarm_rate"):
        return next(p for p in sens["sweeps"][name] if p["value"] == value)["results"]["all"]["labels"][key]

    red_after, judged = red(clean)
    red_before, _ = red(raw)
    res4 = h3.get_num_cells(4)
    big = events[0]

    n = {
        "day": pretty_date(DAY),
        "window_start": pretty_date(meta["days"][0]),
        "window_end": pretty_date(meta["days"][1]),
        "n_days": meta["n_days"],
        "rows_day": f"{rows / 1e6:.1f} million",
        "aircraft_day": f"{aircraft:,}",
        "hexes_seen": f"{len(clean):,}",
        "hexes_world": f"{res4:,}",
        "seen_share": f"{100 * len(clean) / res4:.0f}%",
        "judged": f"{judged:,}",
        "red": f"{red_after:,}",
        "red_before": f"{red_before:,}",
        "red_drop": f"{100 * (1 - red_after / red_before):.0f}%",
        "faulty": f"{verdicts.get('faulty', 0):,}",
        "events": meta["n_events"],
        "events_ml": sum(bool(e[5]) for e in events),
        "big_start": pretty_date(big[0]),
        "big_end": pretty_date(big[1]),
        "big_hexes": big[2],
        "big_peak": f"{big[3]:.0f}%",
        "big_aircraft": f"{big[4]:,}",
        "ml_shared": cmp["shared"],
        "ml_alerts": cmp["alerts_each"],
        "sens_red8": f"{next(p for p in sens['sweeps']['nacp_below'] if p['value'] == 8)['results']['all']['red']:,}",
        "sens_red9": f"{next(p for p in sens['sweeps']['nacp_below'] if p['value'] == 9)['results']['all']['red']:,}",
        "nacp_degraded_share": f"{100 * sum(c for k, c in nacp if k < DEGRADED_NACP_BELOW) / total:.1f}%",
        "india_north_nocov": f"{cov['Amritsar / Jammu'][DAY]['no_coverage_pct']:.0f}%",
        "delhi_judged": f"{cov['Delhi IGI'][DAY]['judged_pct']:.0f}%",
    }
    n.update({
        "faulty_share": f"{100 * verdicts.get('faulty', 0) / aircraft:.1f}%",
        "labels_n": val["n_labels"], "labels_scored": len(val["per_incident"]), "labels_outside": len(val["outside_data_window"]),
        "ctl_fa_stat": pct(det["statistics"]["control_false_alarm_rate"]),
        "ctl_fa_naive": pct(det["red_threshold_baseline"]["control_false_alarm_rate"], 2),
        "ctl_fa_forest": pct(det["forest_same_alert_count"]["control_false_alarm_rate"]),
        "ctl_flagged_stat": det["statistics"]["control_flagged"],
        "ctl_flagged_naive": det["red_threshold_baseline"]["control_flagged"],
        "ctl_measured": f"{sum(c['measured_hex_days'] for c in val['controls']):,}",
        "alerts_stat": f"{det['statistics']['alerts']:,}", "alerts_forest_default": det["forest_default_rate"]["alerts"],
        "alerts_naive": f"{det['red_threshold_baseline']['alerts']:,}",
        "sens_fa_nacp9": pct(sw("nacp_below", 9)), "sens_fa_z25": pct(sw("z_min", 2.5)), "sens_fa_z5": pct(sw("z_min", 5.0)),
        "sens_recall_nacp10": f"{sw('nacp_below', 10, 'recall'):.2f}",
        "spoof_baltic": spoof["regions"]["Baltic / Kaliningrad / Gulf of Finland"]["suspected_hex_days"],
        "spoof_emed": spoof["regions"]["Eastern Mediterranean / Levant"]["suspected_hex_days"],
        "spoof_gulf": spoof["regions"]["Strait of Hormuz"]["suspected_hex_days"],
        "spoof_total": spoof["suspected_hex_days"],
        "spoof_other": spoof["suspected_hex_days"] - sum(spoof["regions"][k]["suspected_hex_days"] for k in ("Baltic / Kaliningrad / Gulf of Finland", "Eastern Mediterranean / Levant", "Strait of Hormuz")),
        "spoof_us": spoof["regions"]["Control: contiguous US"]["suspected_hex_days"],
        "spoof_iberia": spoof["regions"]["Control: Iberia + France"]["suspected_hex_days"],
        "spoof_us_alt": f"{spoof['regions']['Control: contiguous US']['altitude']:,}",
        "spoof_baltic_alt": f"{spoof['regions']['Baltic / Kaliningrad / Gulf of Finland']['altitude']:,}",
        "loc_strong_new": loc["single_strong"]["nls_fixed_scale"]["median_km"], "loc_strong_old": loc["single_strong"]["old_likelihood"]["median_km"],
        "loc_weak_fixed": loc["single_weak"]["nls_fixed_scale"]["median_km"], "loc_weak_free": loc["single_weak"]["nls_fitted_scale"]["median_km"],
        "loc_weak_old": loc["single_weak"]["old_likelihood"]["median_km"],
        "loc_two_multi": loc["two_jammers"]["nls_multi_fit"]["median_km"], "loc_two_old": loc["two_jammers"]["old_likelihood"]["median_km"],
        "loc_calib": f"{loc['calibration_90']['truth_inside']} of {loc['calibration_90']['trials']}",
        "loc_calib_pct": f"{100 * loc['calibration_90']['fraction']:.0f}%",
        "loc_radius": loc["calibration_90"]["median_radius_km"],
        "loc_real_raw": f"{real['transitions_raw']:,}", "loc_real_clean": f"{real['transitions_clean']:,}", "loc_real_aircraft": real["aircraft"],
        "loc_real_rms": f"{real['single']['rms_km']:.0f}", "loc_real_dist": f"{real['old_vs_new_km']:.0f}",
        "loc_real_n_multi": len(real["multi"]),
        "cs_baltic_min": f"{min(cs_vals('baltic', 'Baltic')):.0f}%", "cs_baltic_max": f"{max(cs_vals('baltic', 'Baltic')):.0f}%",
        "cs_baltic_nov": f"{cs_box('baltic', 'Baltic')['per_day']['2025-11-05']['degraded_pct']:.1f}%",
        "cs_baltic_events": len(cs_box("baltic", "Baltic")["events"]),
        "cs_baltic_clusters": len(cs_box("baltic", "Baltic")["localisation"][0]["clusters"]),
        "cs_baltic_trans": f"{cs_box('baltic', 'Baltic')['localisation'][0]['transitions']:,}",
        "cs_baltic_rms": f"{cs_box('baltic', 'Baltic')['localisation'][0]['single_rms_km']:.0f}",
        "cs_baltic_judged": f"{cs_mean('baltic', 'Baltic', '2025-06-12', '2025-06-22', 'judged_hexes'):.0f}",
        "cs_hormuz_early": f"{cs_mean('emed_mideast', 'Strait of Hormuz', '2025-06-12', '2025-06-15'):.1f}%",
        "cs_hormuz_late": f"{cs_mean('emed_mideast', 'Strait of Hormuz', '2025-06-18', '2025-06-22'):.1f}%",
        "cs_hormuz_judged": f"{cs_mean('emed_mideast', 'Strait of Hormuz', '2025-06-12', '2025-06-22', 'judged_hexes'):.0f}",
        "cs_emed_min": f"{min(cs_vals('emed_mideast', 'Eastern Mediterranean', '2025-06-13')):.0f}%",
        "cs_emed_max": f"{max(cs_vals('emed_mideast', 'Eastern Mediterranean')):.0f}%",
        "cs_emed_events": len(cs_box("emed_mideast", "Eastern Mediterranean")["events"]),
        "cs_black_min": f"{min(cs_vals('black_sea', 'Black Sea')):.0f}%", "cs_black_max": f"{max(cs_vals('black_sea', 'Black Sea')):.0f}%",
        "cs_black_nov": f"{cs_box('black_sea', 'Black Sea')['per_day']['2025-11-05']['degraded_pct']:.0f}%",
        "cs_black_events": len(cs_box("black_sea", "Black Sea")["events"]),
        "cs_black_clusters": len(cs_box("black_sea", "Black Sea")["localisation"][0]["clusters"]),
        "cs_delhi_june": f"{cs_mean('india', 'Delhi IGI', '2025-06-12', '2025-06-22'):.1f}%",
        "cs_delhi_nov": f"{cs_box('india', 'Delhi IGI')['per_day']['2025-11-05']['degraded_pct']:.1f}%",
        "cs_delhi_june_max": f"{max(cs_vals('india', 'Delhi IGI')):.1f}%",
        "cs_delhi_events": len(cs_box("india", "Delhi IGI")["events"]),
        "cs_delhi_jumps_nov": cs_box("india", "Delhi IGI")["per_day"]["2025-11-05"]["jump_aircraft_full_res"],
        "cs_delhi_jumps_june": cs_box("india", "Delhi IGI")["per_day"]["2025-06-12"]["jump_aircraft_full_res"],
        "cs_delhi_judged_nov": cs_box("india", "Delhi IGI")["per_day"]["2025-11-05"]["coverage"]["judged_pct"],
        "cs_delhi_judged_june": cs_box("india", "Delhi IGI")["per_day"]["2025-06-15"]["coverage"]["judged_pct"],
        "cs_black_jumps_june": cs_box("black_sea", "Black Sea")["per_day"]["2025-06-12"]["jump_aircraft_full_res"],
        "cs_black_jumps_nov": cs_box("black_sea", "Black Sea")["per_day"]["2025-11-05"]["jump_aircraft_full_res"],
        "cs_black_peak": f"{max(e['peak_pct'] for e in cs_box('black_sea', 'Black Sea')['events']):.0f}%",
        "cs_india_other_min": f"{min(sum(x for k, x in v.items() if k < '2025-07' and x is not None) / sum(1 for k, x in v.items() if k < '2025-07' and x is not None) for v in cs['india_others'].values()):.1f}%",
        "cs_india_other_max": f"{max(sum(x for k, x in v.items() if k < '2025-07' and x is not None) / sum(1 for k, x in v.items() if k < '2025-07' and x is not None) for v in cs['india_others'].values()):.1f}%",
        "led_fixed": sum(i["status"] == "fixed" for i in led), "led_gap": sum(i["status"] == "gap" for i in led),
        "led_risk": sum(i["status"] == "risk" for i in led),
        "tr_days": len(tr["days"]), "tr_blocks": len(tr["blocks"]), "tr_unsampled": tr["unsampled_days_in_calendar"],
        "tr_cal_days": len(tr["calendar"]), "tr_events": tr["n_events"], "tr_edge": tr["durations"]["touching_block_edge"],
        "tr_dur_1": tr["durations"]["days"].get("1", 0), "tr_dur_2": tr["durations"]["days"].get("2", 0),
        "tr_dur_max": max(int(k) for k in tr["durations"]["days"]),
        "tr_top_baltic": sum("Baltic" in r["regions"] for r in tr["recurring"]["top"]),
        "tr_top_other": sum(not r["regions"] for r in tr["recurring"]["top"]),
        "tr_top_n": len(tr["recurring"]["top"]),
        "tr_rec_every": tr["recurring"]["hexes_in_every_block"], "tr_rec_any": f"{tr['recurring']['hexes_in_any_block']:,}",
        "tr_base_cal": tr["baseline_effect"]["two_days_removed"]["calendar"]["flagged_hex_days"],
        "tr_base_proc": tr["baseline_effect"]["two_days_removed"]["processed"]["flagged_hex_days"],
        "tr_base_all": tr["baseline_effect"]["all_days"]["calendar"]["flagged_hex_days"],
        "cs_us_june": f"{sum(v for d, v in cs['controls']['Contiguous US'].items() if d < '2025-07') / 11:.1f}%",
        "ml_jaccard": f"{cmp['jaccard']:.2f}", "ml_seed_overlap": f"{cmp['forest_seed_overlap'][0]:.2f}",
        "ml_forest_usual": f"{100 * cmp['forest_only']['share_usually_degraded']:.0f}%",
        "ml_stat_usual": f"{100 * cmp['statistics_only']['share_usually_degraded']:.0f}%",
    })
    for key, name in {"baltic": "Baltic / Kaliningrad / Gulf of Finland", "black": "Black Sea",
                      "us": "Control: contiguous US", "iberia": "Control: Iberia + France"}.items():
        r, j = red(clean, {**REGIONS, **CONTROLS}[name])
        n[f"red_{key}"] = f"{100 * r / j:.0f}%" if key in ("baltic", "black") else f"{100 * r / j:.1f}%"

    guide = {
        "numbers": n,
        "thresholds": {"nacp_below": DEGRADED_NACP_BELOW, "bad_share": MIN_BAD_SHARE, "min_aircraft": MIN_AIRCRAFT_PER_HEX},
        "nacp": {"date": pretty_date(DAY), "share_pct": {str(k): round(100 * c / total, 3) for k, c in nacp}},
    }

    def state(k, p):
        return 0 if k < MIN_AIRCRAFT_PER_HEX else 3 if p > RED_PCT else 2 if p > YELLOW_PCT else 1

    cells = [[round(lo, 1), round(la, 1), state(k, p), int(k), int(round(p))] for la, lo, k, p in clean]
    return guide, {"date": pretty_date(DAY), "cells": sorted(cells, key=lambda c: c[2])}


def fill_pages(numbers: dict) -> int:
    changed = 0
    for page in sorted(DOCS.glob("*.html")):
        old = page.read_text(encoding="utf-8")
        new = fill(old, numbers)
        if new != old:
            page.write_text(new, encoding="utf-8", newline="\n")
            changed += 1
    return changed


def runbook(numbers: dict) -> list:
    """Steps of chapter 21: command, what to expect, cost. Observed figures come from the backfill log and guide numbers."""
    import csv
    import statistics

    log = [r for r in csv.DictReader(open(DOCS.parent / "data" / "backfill_log.csv", encoding="utf-8")) if r["status"] == "ok"]
    gb = statistics.median(float(r["raw_mb"]) for r in log) / 1000
    mins = statistics.median(float(r["seconds"]) for r in log) / 60
    mb = statistics.median(float(r["output_mb"]) for r in log)
    n = numbers
    return [
        {"title": "Get the code and install it", "cmd": ["git clone https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B.git", "cd GNSS-jamming-detection-ADS-B",
                                                       "py -m venv .venv", ".\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt"],
         "expect": "pip ends with 'Successfully installed' and a long list that includes duckdb, h3, pyarrow and streamlit.", "cost": "A few minutes. Python 3.12 or newer."},
        {"title": "Run the tests", "cmd": [".\\.venv\\Scripts\\python.exe -m ruff check .", ".\\.venv\\Scripts\\python.exe -m pytest -q"],
         "expect": "ruff prints 'All checks passed!'. pytest ends with a line such as 'N passed' and no failures or errors.", "cost": "About one minute. No network, no data."},
        {"title": "Download and process one day", "cmd": [".\\.venv\\Scripts\\python.exe -u scripts\\backfill.py --dates 2025-06-12"],
         "expect": f"A progress line per stage, then a row in data/backfill_log.csv with status ok. The median over the 'ok' days in the log is {gb:.1f} GB downloaded, {mins:.0f} minutes and {mb:.0f} MB kept. The download is deleted afterwards.",
         "cost": f"About {gb:.1f} GB of free disk during the run, about {mins:.0f} minutes. It refuses to start with under 15 GB free and resumes if interrupted."},
        {"title": "Run the long backfill (optional)", "cmd": [".\\.venv\\Scripts\\python.exe -u scripts\\backfill.py"],
         "expect": "One log row per day from scripts/backfill_days.txt. Days missing from the archive are logged as missing, not retried.",
         "cost": "156 planned days: 16 to 28 hours. Trim scripts/backfill_days.txt first if that is too long. Run it in its own PowerShell window."},
        {"title": "Score the detectors against the labels", "cmd": [".\\.venv\\Scripts\\python.exe -X utf8 -m gnssjam.label_metrics"],
         "expect": f"A JSON block per detector. For the statistical detector: alerts {n['alerts_stat']}, recall 1.0 over {n['labels_scored']} scored labels, control false alarm rate {n['ctl_fa_stat']}. Rerunning on the same days reproduced the file exactly.",
         "cost": "About 6 minutes."},
        {"title": "Spoofing summary", "cmd": [".\\.venv\\Scripts\\python.exe -X utf8 -m gnssjam.spoof_report"],
         "expect": f"One line per region with jump, cluster and altitude counts, ending with 'all suspected hex-days: {n['spoof_total']}' (Baltic {n['spoof_baltic']}, Eastern Mediterranean {n['spoof_emed']}, Gulf {n['spoof_gulf']}, none in the controls; the remaining {n['spoof_other']} are outside every named region).",
         "cost": "A minute or two once the per-day spoofing files exist (python -m gnssjam.spoof_scan builds them, about 74 seconds per day)."},
        {"title": "Case studies and trends", "cmd": [".\\.venv\\Scripts\\python.exe -X utf8 -m gnssjam.case_studies", ".\\.venv\\Scripts\\python.exe -X utf8 -m gnssjam.trends"],
         "expect": f"case_studies prints one line per region with the degraded share for every processed day. trends prints the blocks ({n['tr_blocks']}), the number of events ({n['tr_events']}) and the baseline comparison.",
         "cost": "A few minutes. Both write JSON under docs/assets/data/."},
        {"title": "Rebuild the app data and the guide numbers", "cmd": [".\\.venv\\Scripts\\python.exe -m gnssjam.build_demo", ".\\.venv\\Scripts\\python.exe -m gnssjam.demo_extras", ".\\.venv\\Scripts\\python.exe scripts\\guide_data.py"],
         "expect": "demo_extras lists the files in data/demo/ with sizes: together under one megabyte. guide_data ends with 'pages updated: N'.",
         "cost": "A few minutes."},
        {"title": "Run the app", "cmd": [".\\.venv\\Scripts\\python.exe -m streamlit run app/streamlit_app.py"],
         "expect": "A local URL. The map shows hatched grey over oceans, and the View box lists World and the four case studies.", "cost": "Seconds."},
        {"title": "Preview the guide", "cmd": [".\\.venv\\Scripts\\python.exe -m http.server -d docs 8000"],
         "expect": "Open http://localhost:8000. The contents page lists chapters 00 to 22. Figures load from assets/ and numbers are filled in.", "cost": "Seconds."},
        {"title": "Deploy", "cmd": ["See docs/DEPLOY.md"],
         "expect": "Two sign-ins by you: Streamlit Community Cloud for the app and GitHub Pages for the guide.", "cost": "About ten minutes."},
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fill", action="store_true", help="only fill the pages from the existing guide.json")
    if not ap.parse_args().fill:
        guide, day_map = compute()
        DATA.mkdir(parents=True, exist_ok=True)
        (DATA / "guide.json").write_text(json.dumps(guide, indent=1), encoding="utf-8", newline="\n")
        (DATA / "map.json").write_text(json.dumps(day_map, separators=(",", ":")), encoding="utf-8", newline="\n")
    numbers = json.loads((DATA / "guide.json").read_text(encoding="utf-8"))["numbers"]
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from guide_questions import questions

    (DOCS / "assets" / "questions-data.js").write_text(
        "// Generated by scripts/guide_data.py from scripts/guide_questions.py. Do not edit.\nwindow.QUESTIONS = "
        + json.dumps(questions(numbers), indent=1, ensure_ascii=False) + ";\n", encoding="utf-8", newline="\n")
    (DATA / "runbook.json").write_text(json.dumps(runbook(numbers), indent=1), encoding="utf-8", newline="\n")
    print("pages updated:", fill_pages(numbers))


if __name__ == "__main__":
    main()

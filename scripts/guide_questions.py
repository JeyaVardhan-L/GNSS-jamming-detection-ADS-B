"""The interview questions of the field guide (questions.html), with numbers filled from guide.json.

Each question is {cat, q, a (HTML), src}. `src` is "path#name": the file and a name that must appear in it. `tools/guide/build.py --check`
fails if either has moved. `scripts/guide_data.py` writes docs/assets/questions-data.js from this list.
"""


def questions(n: dict) -> list:
    Q = []

    def add(cat, q, a, src):
        Q.append({"cat": cat, "q": q, "a": "".join(f"<p>{p}</p>" for p in a.split("\n\n")), "src": src})

    add("Basics", "What is GNSS, and what does a receiver measure?",
        "GNSS means global navigation satellite systems: GPS, GLONASS, Galileo, BeiDou and NavIC. A receiver measures how long each satellite's signal took to arrive and turns each time into a distance.\n\nFour or more distances give a position and the receiver's clock error. The signals are weak, which is why a small transmitter nearby can drown them.",
        "src/gnssjam/config.py#DEGRADED_NACP_BELOW")
    add("Basics", "What is the difference between jamming and spoofing?",
        "Jamming adds noise so the receiver cannot lock on, and the aircraft reports poor accuracy. Spoofing sends a convincing fake signal, so the receiver may report a wrong position with good accuracy.\n\nThat is why accuracy alone cannot find spoofing, and why the project keeps a separate spoofing layer.",
        "src/gnssjam/spoofing.py#confident_but_wrong")
    add("Basics", "Why is this called GNSS and not GPS jamming?",
        "Jammers usually hit the shared L1 band, which carries GPS, Galileo, BeiDou and part of GLONASS together. ADS-B carries one accuracy value for the aircraft and says nothing about which system was affected, so I can only say GNSS-band interference.",
        "src/gnssjam/config.py#DEGRADED_NACP_BELOW")
    add("ADS-B", "What is NACp and why does the project rest on it?",
        f"NACp is the navigation accuracy category for position. An aircraft broadcasts it to say how well it believes its own position is known. I count an aircraft as degraded when NACp is below 8 for at least half of its reports in a hexagon. On 15 June 2025, {n['nacp_degraded_share']} of airborne reports were below 8, so the cutoff separates a small tail from healthy aircraft.",
        "src/gnssjam/config.py#MIN_BAD_SHARE")
    add("ADS-B", "Where does the data come from, and who owns it?",
        "From the adsb.lol historical archive, built by volunteer receivers, under the Open Database Licence. Derived tables in this repository are aggregates and keep that licence, with credit to adsb.lol contributors.",
        "src/gnssjam/download.py#day_dir")
    add("ADS-B", "Why does the map have holes?",
        "Coverage depends on volunteer receivers and on aircraft flying there. Oceans, much of Africa and closed airspace have no reports. Amritsar and Jammu have none at all in this data. The map draws those as hatched grey, never as clean.",
        "src/gnssjam/coverage.py#state")
    add("Pipeline", "Walk me through the pipeline in one minute.",
        "A daily archive is streamed, one point per aircraft per minute is kept, each point is placed in an H3 hexagon, and per-hexagon tables are written. Faulty transponders are removed. Events are hexagons much worse than their own past. Spoofing summaries and transition points are stored in the same pass so the raw file can be deleted.",
        "src/gnssjam/backfill.py#backfill_day")
    add("Pipeline", "Why delete the raw files?",
        "Each day is about 3.4 GB and the kept tables are about 22 MB. The backfill never keeps more than one raw day, so a full run does not fill the disk. The per-day tables already hold what the later analyses need, which is why they can be rerun.",
        "src/gnssjam/backfill.py#clean_raw")
    add("Pipeline", "What stops the backfill from filling the disk?",
        "A free-space check before each day. Under 15 GB free it stops safely, and rerunning resumes from the log.",
        "src/gnssjam/backfill.py#free_gb")
    add("Pipeline", "Why does the database timezone matter?",
        "Days are UTC days. If DuckDB used the computer's timezone, reports near midnight would land in the wrong day and the tables would depend on where the code ran. The connection sets it to UTC and a test guards it.",
        "src/gnssjam/db.py#connect")
    add("Pipeline", "Why H3 hexagons at resolution 4?",
        "A hexagon has six equal neighbours, which makes spatial grouping fair, and resolution 4 is about 22 km on an edge, large enough to hold several aircraft and small enough to show a regional pattern.",
        "src/gnssjam/config.py#H3_RESOLUTION")
    add("Detection", "How do you ignore a single broken transponder?",
        f"Leave-one-out. For each aircraft, I compare it with the other aircraft in the same hexagon and hour. If it is bad while its peers are fine, its transponder is the likely fault. On the reference day that removed {n['faulty']} aircraft, and it cut red hexagons worldwide by {n['red_drop']} but in the Baltic by far less, so real hotspots stay.",
        "src/gnssjam/noise.py#aircraft_stats")
    add("Detection", "How does the event detector decide a hexagon got worse?",
        "A robust z-score against the hexagon's own previous seven days: the median and the median absolute deviation, so one odd day does not distort the baseline. It also needs at least 10% degraded and 10 points above the hexagon's own median.",
        "src/gnssjam/detect_stat.py#flag_hex_days")
    add("Detection", "Why does it find so little in the Baltic?",
        f"Because the Baltic is always bad. The detector looks for change from a hexagon's own normal. In the Baltic box it found {n['cs_baltic_events']} events while {n['cs_baltic_min']} to {n['cs_baltic_max']} of aircraft were degraded every day. A hotspot map shows that region; an event list shows what just changed.",
        "src/gnssjam/detect_stat.py#baseline_values")
    add("Detection", "What happens to the baseline when days are missing?",
        f"By default it uses the previous seven calendar days that were processed and needs three. A second mode borrows the previous seven processed days within 21 days. With two days removed the two modes flag {n['tr_base_cal']} and {n['tr_base_proc']} hexagon-days against {n['tr_base_all']} with all days, so the choice matters little and missing days matter a lot.",
        "src/gnssjam/detect_stat.py#MAX_BASELINE_GAP")
    add("Detection", "Why is the Isolation Forest only a comparison?",
        f"At the same number of alerts it shares {n['ml_shared']} of {n['ml_alerts']} with the statistical rule. The forest flags hexagons that are usually degraded; the rule flags jumps above a hexagon's own normal. It matched the rule on recall and did not beat it on anything I measured, and it is harder to explain.",
        "src/gnssjam/compare_ml.py#compare")
    add("Detection", "Which threshold matters most?",
        f"The NACp cutoff. Moving it from 8 to 9 raised red hexagon-days about twelve times and control false alarms from {n['ctl_fa_stat']} to {n['sens_fa_nacp9']}. A cutoff of 10 lost all labelled incidents. The defaults are kept because they sit on the stable side of that jump, not because they were proven best.",
        "src/gnssjam/sensitivity.py#run")
    add("Coverage", "What are the map states?",
        "Five: no coverage (hatched grey), too few aircraft to judge (light grey), clean, degraded (yellow and red), and suspected spoofing (violet). A hexagon needs five aircraft before it is judged.",
        "src/gnssjam/coverage.py#state")
    add("Coverage", "Why is empty space not clean?",
        "No receiver heard any aircraft there, so nothing can be said. Drawing it as clean would claim a measurement that never happened.",
        "src/gnssjam/coverage.py#uncovered_cells")
    add("Spoofing", "How do you look for spoofing if NACp cannot show it?",
        "With track checks: impossible jumps between consecutive positions, many aircraft reporting the same wrong position, altitude disagreement against peers, and tracks that look confident but wrong. A hexagon-day is suspected spoofing when enough aircraft are flagged by the jump or cluster checks.",
        "src/gnssjam/spoofing.py#assess")
    add("Spoofing", "What did the spoofing layer find, and can you trust it?",
        f"{n['spoof_baltic']} suspected hexagon-days in the Baltic, {n['spoof_emed']} off the Eastern Mediterranean coast, {n['spoof_gulf']} in the Gulf and none in the US or Iberia controls. There is no dated spoofing label in the window, so it is consistent with reports and not validated.",
        "src/gnssjam/spoof_report.py#region_table")
    add("Spoofing", "Why exclude some jumps?",
        "The first scan was dominated by test addresses like 123456 shared by many aircraft and by jumps over 3,000 km that are two aircraft sharing one address. Both are excluded and the altitude check is reported but kept out of the suspected flag, because it fires more in the US than in any conflict region.",
        "src/gnssjam/spoofing.py#MAX_JUMP_KM")
    add("Localisation", "How do you estimate where interference comes from?",
        "Where an aircraft loses and regains accuracy marks where it crossed the edge of the interference's reach. The radio horizon at that altitude gives a circle of the right radius around the aircraft. The source lies near the circles' meeting point, found by robust least squares.",
        "src/gnssjam/locate_nls.py#horizon_km")
    add("Localisation", "How do you handle several jammers?",
        "Cluster the intersections of random circle pairs with DBSCAN, then fit each dense cluster separately. On simulations it is better than one fit but not good: the median error for two jammers is about the same order as their separation.",
        "src/gnssjam/locate_nls.py#fit_multi")
    add("Localisation", "How honest is the uncertainty?",
        f"A bootstrap resamples the transitions and refits; the 90% region holds the truth in {n['loc_calib']} simulated trials. That is the best case, because the simulation uses the same model as the fit. The region ignores model error, so on real data it is optimistic.",
        "src/gnssjam/locate_nls.py#bootstrap_region")
    add("Localisation", "When does the new method fail?",
        f"With a weak jammer. If the interference reaches only part of the radio horizon, the fixed-horizon fit is wrong by {n['loc_weak_fixed']} km. Fitting the scale fixes it on simulations. The residual of the fit is the only warning.",
        "src/gnssjam/locate_nls.py#fit_nls")
    add("Localisation", "Why did you drop the old method?",
        f"On real Baltic data, two runs with the same settings put it 459 km from the new method's estimate in one run and {n['loc_real_dist']} km in the next (the first figure is recorded in docs/LOCALISATION.md). Its subsample changed with database row order. A method that is not repeatable cannot be trusted. It remains in the repository for comparison.",
        "src/gnssjam/locate.py#load_reports")
    add("Validation", "How did you validate the detector?",
        f"With {n['labels_n']} labelled public incidents, of which {n['labels_scored']} have a date and place inside the data window. It found all four, with {n['ctl_fa_stat']} false alarms in quiet control regions. A plain red threshold raised {n['ctl_flagged_naive']} alerts there against {n['ctl_flagged_stat']}.",
        "src/gnssjam/label_metrics.py#score")
    add("Validation", "Why is four out of four a weak result?",
        "The Gulf was among the worst places in the data, so almost any detector would catch it. All four labels are in one region, and their sources include maps drawn from ADS-B, the same signal I use. I treat it as a smoke test, not proof.",
        "src/gnssjam/label_metrics.py#window_days")
    add("Validation", "What counts as a label and what does not?",
        "A row with a source I read, a date and a place can score recall. Aggregate reports, such as Indian parliamentary replies and EASA bulletins, are context only. They never count as recall or false-alarm truth.",
        "src/gnssjam/labels.py#classify")
    add("Case studies", "What did you find at Hormuz in June 2025?",
        f"The largest event ran from {n['big_start']} to {n['big_end']}, {n['big_hexes']} hexagons and {n['big_aircraft']} aircraft. UKMTO and JMIC advisories describe interference in the same place and days. The degraded share in the box rose from {n['cs_hormuz_early']} to {n['cs_hormuz_late']}. The evidence supports the event, with the caveat that the advisory maps partly use ADS-B.",
        "src/gnssjam/case_studies.py#build")
    add("Case studies", "Can you confirm the interference India reported?",
        "No. The replies give counts without dates or places, and Amritsar and Jammu have no aircraft reports in this data. Delhi is partly covered and shows no clear rise on one November day. I report the gap and draw no clean map there.",
        "src/gnssjam/region_coverage.py#day_coverage")
    add("Case studies", "What is the Alaska result in the hotspot list?",
        f"Of the top {n['tr_top_n']} recurring hexagons, {n['tr_top_other']} are in southern Alaska, red on every processed day. I did not investigate. It could be real interference or equipment that reports low accuracy there, and no label covers it, so it stays unexplained.",
        "src/gnssjam/trends.py#recurring_hotspots")
    add("Limits", "What is the biggest limit of this project?",
        f"The data. Only {n['tr_days']} days are processed, in two blocks, and only four dated and located labels exist inside them. Every result is from that sample, and the long backfill would test whether it holds.",
        "src/gnssjam/trends.py#build")
    add("Limits", "What did you not read?",
        "The Stanford paper only through its method section, and I opened no EUROCONTROL document. I say nothing about their results. The transition-point idea follows a paper I read in full.",
        "src/gnssjam/locate_nls.py#fit_multi")
    add("Engineering", "How do tests run without the network?",
        "On small fixtures and synthetic tracks with known answers: spoofing checks, localisation on simulated jammers, backfill resume and the disk guard, coverage states, the label schema and the baseline handling. CI runs ruff and pytest only.",
        "src/gnssjam/backfill.py#is_done")
    add("Engineering", "How do the guide numbers stay true?",
        "Every number in the guide comes from a JSON file regenerated by one script. A test fails if a page asks for a number the script does not produce, so the text cannot drift from the code.",
        "scripts/guide_data.py#fill_pages")
    add("Engineering", "What is in the app and what does it need?",
        "A map with the five states, a day slider, layers for events, source estimates and spoofing, and a picker for the four case studies. It reads about 0.8 MB under data/demo, so it runs on a free host.",
        "app/streamlit_app.py#load_case_studies")
    return Q

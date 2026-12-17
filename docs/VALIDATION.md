# Validation against labels

Code: `src/gnssjam/label_metrics.py`. Output: `docs/assets/data/validation.json`. Labels and their sources: `docs/LABELS.md`.
Data: the 11 days 12 to 22 June 2025 only.

## What can be scored
Only **four** labels are dated and located inside the data window (HORMUZ-01 to 04, from UKMTO and JMIC, 16, 17, 18 and 20 June).
Eight others are outside the window (Baltic, EASA regions, Denver, Delhi and the north India label end before 12 June 2025 or have no start date). Six Indian airport
labels overlap the window but are aggregates, so they are shown as context, never as truth. Amritsar has no coverage at all.
The Gulf labels cite maps built from ADS-B as well, so they are not independent of this method.

## Results
Recall is "at least one flagged hexagon inside the label's box on the label's day". The false alarm rate is flagged hex-days divided by measured hex-days
(5 or more aircraft) over three control regions: contiguous US, Iberia and France, Germany. Controls have no interference reported in any
source read; that is not proof of quiet, so some "false alarms" may be real.

| Detector | Alerts | Recall (4 labels) | Control false alarm rate |
|---|---|---|---|
| Statistical (robust z, default) | 940 | 4 of 4 | 0.046% (36 of 77,994) |
| Isolation Forest, same number of alerts | 940 | 4 of 4 | 0.026% (20) |
| Isolation Forest, its default rate | 298 | 4 of 4 | 0.006% (5) |
| Plain red threshold (over 10% degraded, no history) | 10,282 | 4 of 4 | 0.69% (536) |

- **All four find all four.** That says little: the Gulf was among the worst regions in the data, and the Hormuz boxes are large. A weaker
  detector would also pass. The informative column is false alarms, where the statistical rule raises 15 times fewer alerts in the
  control regions than the plain threshold.
- **Time to detect.** The statistical detector's first flag in the Gulf boxes is on 15 June, one day before the first label date (16 June) and up
  to five days before the later ones. The label dates are when the advisories were issued, not when the interference started, so this says the detector
  saw something at or before the advisories, not that it beat them. The detector needs three days of history, so it cannot flag before 15 June at all.
  Time resolution is one day.
- **Forest versus statistics.** At the same alert count they share 132 of 940 alerts (Jaccard 0.08). The forest's alerts are hexagons that are usually degraded (92%
  of its alerts); the statistical rule flags jumps above a hexagon's own normal. They answer different questions, and the labels cannot say which question matters.
- **Aggregate context.** Of the labelled Indian airports in the window, Mumbai had 4 flagged of 219 measured hex-days (1.8%), Kolkata, Hyderabad, Bangalore and Chennai
  0 flagged (Chennai 0 of 44), and Amritsar 0 measured. The reports behind these labels give no dates, so this is not a test.

## Not tested
- Recall on short, hour-scale events; the data and detectors are daily.
- Baltic, Black Sea and Eastern Mediterranean at event level: no dated, located source for the window was found.
- Any label for spoofing inside the window (none exists in the sources read).

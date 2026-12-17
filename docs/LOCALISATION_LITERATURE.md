# Localisation literature: what was read, and how far

Read on 17 December 2026. "Read" below means the text reached this project; everything else is flagged.

## Read in full
**Schaefer, Soeruer, Kippak, Sadrak, "Jammer on the Horizon: A Robust Method for GPS Jammer Localization Using ADS-B Data"**,
ION GNSS+ 2023, doi 10.33012/2023.19393 (SeRo Systems, Estonian Air Navigation Services, Estonian regulator TTJA).
- Detects interference from drops of NIC below 6 in a purpose-built receiver network; filters persistent avionics faults
  (aircraft with 25% or more of their time at low NIC), extreme manoeuvres, and isolated events (agglomerative clustering
  with 50 km and 30 minute limits). One year (Aug 2022 to Aug 2023): 311,925 raw anomalies, 9,330 after filtering, 1,901 events.
- Localisation: the start or end of a NIC anomaly marks where the aircraft crossed the jammer's radio horizon. The horizon is
  reciprocal, so the jammer lies on a circle around the aircraft; intersections of several circles give the position.
  It assumes a jammer strong enough to deny GPS out to its full radio horizon (400 to 500 km for cruise altitudes). No power model.
- Evidence: two Baltic cases (9 Jan 2023, and a jammer active 26 to 28 Jul 2023 near Lake Ladoga). **There is no ground truth.**
  The authors compared the estimates with an airbase about 40 km and about 20 km from their estimates, and say so.
- Stated limits: worse with several jammers (intersections pile up in several places); the full-horizon assumption does not hold for all events.
- This is the method `locate_nls.py` follows, with a different solver (robust non-linear least squares instead of a density map of intersections).

## Read in part
**Liu, Lo, Blanch, Chen, Walter, "Locating GNSS Interference Sources using ADS-B with Non-linear Least Squares"**,
NAVIGATION 72(3), 2025, doi 10.33012/navi.716 (Stanford GPS Lab). This is the Stanford NLLS work the task asked for.
- Read from the page text: abstract, introduction, section 2.1 (assumptions), 2.2 (model), 2.3.1 and the start of 2.3.2.
  **Not read in verbatim text: the rest of 2.3.2, the error-bound section, results, conclusion and appendices.** The
  statements about results below come from a machine summary of the page and are not verified.
- Method as read: NIC is mapped to an estimated received jamming power (NIC 0 at or above -115 dBW, which assumes a C/N0 tracking threshold of
  25 dB-Hz; NIC 1 to 6 between -120 and -115 dBW; NIC 7 and above unaffected). Received power is predicted with free-space loss, an assumed
  jammer antenna gain of 1, an RTCA minimum-performance GNSS antenna pattern, and a line-of-sight test using the Earth's curvature. Location
  (x, y, z) and transmit power are found by weighted non-linear least squares, solved by Gauss-Newton from a grid of starting points. Weights come
  from a covariance with 20 s autocorrelation between points of one aircraft.
- Stated assumptions: unobstructed free-space propagation, enough receiver coverage, one source, static and continuously transmitting
  omnidirectional jammer. The transmit power estimate absorbs unmodelled offsets, so it is a relative strength.
- Abstract claim: localisation within a 0.1 degree error margin in latitude and longitude, on recorded ADS-B data of a 2022 interference event
  near Denver International Airport. Error bounds and heatmaps quantify uncertainty.
- **Difference from this project.** It fits every ADS-B point through a power model, while `locate_nls.py` fits only transition points and
  needs no power model. Our code does not reproduce the Stanford paper and makes no claim to match its accuracy.

**Liu, Lo, Walter, "GNSS Interference Source Localization Using ADS-B Data"**, ION ITM 2022. Text extracted, read for abstract, method and results
headings only. Describes a grid-search probability model: a jammer at each ground grid point and power level, predicted effect on nearby aircraft,
compared with the NIC values observed; also uses the radio horizon formula 4.12 (sqrt(h) + sqrt(a)) km. Tested on simulated data, where the
reported result recovered a 1,000 W jammer at the centre of the airspace. Not read end to end.

## Not read
- **EUROCONTROL.** Only search-result summaries of an EUROCONTROL briefing and an ICAO EUR/MID webinar were seen. They were not opened,
  so nothing is said here about EUROCONTROL's method. The Schaefer paper's table of prior work lists related OpenSky-based studies
  (Jonas and Vitan 2019, Dacus et al. 2022, Figuet et al. 2022, Fol and Felux 2022 and others) and is the only place those are described, second hand.
- Other Stanford papers (Liu et al. 2022 ION GNSS+, 2023), and the Stanford RFI monitoring site.

## What this means for our claims
Estimates from `locate_nls.py` are estimates from circles. The Schaefer paper itself found no ground truth for its own cases, and neither do we.
Where our result lands near a place, that is a coincidence of geometry until someone with a direction finder says otherwise.

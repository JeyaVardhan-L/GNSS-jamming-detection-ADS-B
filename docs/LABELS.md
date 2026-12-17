# Labelled incidents: what each source says

`data/labels/incidents.csv` has 18 rows and `data/labels/controls.csv` 3 quiet regions. Read by
`src/gnssjam/labels.py`, which checks the schema. Each source below was opened and read for this project on
17 December 2026, apart from the ones listed under "Could not confirm".

**Dated and located labels are rare.** Inside the processed days (12 to 22 June 2025) there are four, all about
the Gulf and Strait of Hormuz. Everything else is an aggregate report: a region and a period, or counts, with no
per-incident dates. Aggregates are kept as context and are never used as recall or false-alarm truth.

## Read and used
| Source | What it says | Used as |
|---|---|---|
| [UKMTO Advisory 023-25](https://mscio.eu/media/documents/20250616-UKMTO_ADVISORY_023-25.pdf), 16 Jun 2025 | Reports and AIS monitoring confirm increasing electronic interference in the Gulf and Strait of Hormuz, hitting AIS position reporting. No source named. | HORMUZ-01, dated+located, high |
| JMIC Advisory Note 008-25, updates [006](https://mscio.eu/media/documents/008_JMIC_Advisory_Note_11_JUNE_2025_Update__006.pdf) (17 Jun), [007](https://www.mscio.eu/media/documents/008_JMIC_Advisory_Note_18_June__Update__007.pdf) (18 Jun), [009](https://mscio.eu/media/documents/008_JMIC_Advisory_Note__Update__009.pdf) (20 Jun) | Persistently high GNSS interference near Bandar Abbas, the Strait and the Arabian Gulf; on 20 June less in the Strait, more widespread in the central Gulf. | HORMUZ-02 to 04, dated+located, medium |
| [EASA SIB 2022-02R3](https://ad.easa.europa.eu/blob/EASA_SIB_2022_02_R3.pdf/SIB_2022-02R3_1), 5 Jul 2024 | Since February 2022 more jamming and spoofing, around conflict zones and in the south and eastern Mediterranean, Black Sea, Middle East, Baltic Sea and Arctic. The list of affected FIRs is on a web page. | BALTIC-02, EMED-01, MIDEAST-01, BLACK-01, aggregate, high |
| [Council of the EU note 9188/25](https://data.consilium.europa.eu/doc/document/ST-9188-2025-INIT/en/pdf), 21 May 2025 | Lithuania, Estonia and Finland: jamming and spoofing in Baltic airspace since 2022, strongly up since August 2024. Aircraft counts per month (for example Lithuania 556 in March 2024, 1,185 in January 2025). | BALTIC-01, aggregate, medium (written by affected states) |
| [CISA Insights, Denver](https://www.cisa.gov/sites/default/files/2023-02/CISA-Insights_GPS-Interference_508.pdf) | A 33-hour interference event near Denver airport in January 2022 from a transmitter errantly broadcasting on the GPS frequency. Month only. | DENVER-01, outside our data, medium |
| [Rajya Sabha starred question 5](https://sansad.in/getFile/annex/269/AS5_m5Q5jl.pdf?source=pqars), 1 Dec 2025 | Spoofing reported by flights approaching runway 10 at Delhi. DGCA circular ANSS AC 01 of 2023 dated 24.11.2023 and a DGCA SoP dated 10 Nov 2025 for Delhi. Reports since November 2023 from Kolkata, Amritsar, Mumbai, Hyderabad, Bangalore and Chennai. No dates or counts. | INDIA-DEL-01 and six airport rows, aggregate, medium |

## Could not confirm, so not used as fact
- **"About 465 incidents, Nov 2023 to Feb 2025, mostly Amritsar and Jammu."** Several news summaries attribute it to a
  Lok Sabha reply in March 2025. The primary text and the article itself could not be read here, and the December 2025
  Rajya Sabha reply above contains no counts. It is kept as one low-confidence row (INDIA-NORTH-01).
- **Later national totals** (1,951 and 2,354 incidents): reported in news only, not entered.
- **Delhi "623 incidents in January and February 2025":** a headline in search results only. Not entered.
- **EASA's weekly FIR table:** only a second-hand summary of the page was available, so no FIR flags are used.
- **Denver exact days and radius:** not in the CISA document. The circle radius in the file is ours.

## Caveats that matter
- The JMIC notes and the UKMTO advisory show **gpsjam.org maps**, which are built from ADS-B like this project. The
  Hormuz labels are therefore not independent of the data being tested. UKMTO also cites AIS monitoring and vessel
  reports, and says so.
- **Boxes and circles are ours.** Sources name regions; they do not draw them.
- **Controls** are regions with good coverage where none of the sources read mention interference. That is not proof
  of quiet. Alerts there are counted as false alarms, which can overstate the real rate.
- No primary source was found for the **Black Sea or Eastern Mediterranean for dates inside the window**. Those
  regions can only be compared at region level.

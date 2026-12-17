# Spoofing: what can and cannot be seen

## Why NACp is not enough
NACp is the aircraft's own statement of how accurate its position is. A jammed receiver loses the satellites and
the statement collapses, which is what the jamming maps read. A spoofed receiver is given forged signals that it
accepts, so it computes a confident position that is wrong. Nothing in NACp changes. Nor does NACp say which
constellation was affected, because the aircraft reports one fused value.

So spoofing has to be looked for in the track: where the aircraft says it is, how that moves, and how it relates
to its neighbours. `src/gnssjam/spoofing.py` has four checks. Each returns the evidence behind its answer.

| Check | Question | Fires when | Known ways it is wrong |
|---|---|---|---|
| Jumps | Did it move faster than possible, or than it says? | Step of at least 10 km at over 1,000 kt, or over 600 kt and more than 300 kt away from reported ground speed | Position glitches in an otherwise healthy receiver; old equipment; military aircraft. Positions from multilateration and TIS-B are ignored, because the network computes those. |
| Altitude | Is GNSS altitude minus barometric altitude far from its neighbours' value? | More than 1,000 ft (or 4 robust standard deviations) from the median of at least 5 neighbours | Wrongly set altimeter, sparse areas (too few neighbours, then it stays silent), steep weather gradients over short distances. |
| Clusters | Do 5 or more aircraft report one place (within 1 km) in the same minute? | As stated | Genuine stacks over an airport or formation flights. |
| Rings | Do many reported positions lie on one circle? | 8 or more points, circle spread under 5%, covering at least 200 degrees | Needs many victims in one minute, so it will rarely fire. |

A fifth item is a combination: **confident but wrong** means a check fired while the aircraft reports NACp of 8 or
more. That is the case jamming maps cannot see.

## What a flag means
"This looks wrong in a way jamming alone would not explain." It is not proof. The reasons are kept with the flag so
a person can judge them. Jammed aircraft that stop reporting positions are not flagged by any of these checks.

## How it is stored
Spoofing is computed while a day is streamed, because raw files are deleted afterwards. Only compact per-hexagon,
per-hour counts and a small sample of example tracks are kept. Spoofing is shown as its own layer, never mixed into
the jamming colours.

## Results on 12 to 22 June 2025
Run with `python -m gnssjam.spoof_scan` then `python -m gnssjam.spoof_report`; numbers in
`docs/assets/data/spoofing.json`. A hexagon-day is "suspected" when at least 3 aircraft were flagged by the jump
or cluster checks and they were at least 10% of the aircraft heard. Those two limits are ours, chosen after looking at the
first run, so the quiet-region result below is a sanity check on them and not a measured error rate.

| Region | Jump flags | Cluster flags | Altitude flags | Suspected hexagon-days |
|---|---|---|---|---|
| Baltic / Kaliningrad / Gulf of Finland | 2,046 | 11 | 400 | 84 (25 distinct hexagons) |
| Eastern Mediterranean / Levant | 1,925 | 856 | 557 | 39 (10 hexagons) |
| Persian Gulf / Strait of Hormuz | 768 | 60 | 227 | 9 (5 hexagons) |
| Black Sea | 562 | 0 | 271 | 0 |
| Control: contiguous US | 412 | 75 | 22,248 | 0 |
| Control: Iberia and France | 152 | 0 | 483 | 0 |

- **Where.** The Baltic hexagons sit around Kaliningrad (about 54.5 to 54.9 N, 19.8 to 21.7 E). The Eastern
  Mediterranean ones are off the coast of Lebanon and northern Israel (about 33 N, 34 to 35 E) and are present on
  10 of 11 days. The Gulf ones are near the Strait of Hormuz (about 27 N, 56 E).
- **Against the labels.** The Council of the EU note and EASA name the Baltic and the south and eastern
  Mediterranean for jamming and spoofing. UKMTO and JMIC describe the Gulf and Strait of Hormuz, but as electronic or
  GNSS interference without saying spoofing. So the flags fall in regions where spoofing is documented in general or
  interference is documented, which fits. **No source read for this project gives a dated, located spoofing event inside the
  12 to 22 June window**, so there is nothing to score recall against. This is a consistency check, not a validation.
- **Quiet regions.** Neither control region has a suspected hexagon-day. The US control has many altitude flags,
  more than every conflict region together, which is why that check is reported but is not part of the suspected flag.
  It probably reflects aircraft types whose geometric altitude is reported with a different reference, which we did not investigate.
- **Confident but wrong.** In the three flagged regions, 307 of 516 jump or cluster flags (Baltic), 1,024 of 1,226
  (Eastern Mediterranean) and 101 of 139 (Gulf) came from aircraft reporting NACp of 8 or more. These are the cases the
  jamming map cannot show. Some of these may be glitches in single receivers.
- **First-run fix.** The first scan counted aircraft using test addresses (123456, 999999) and 'jumps' of over
  3,000 km in under five minutes, which are two aircraft sharing one address. Both are now excluded. The regional
  numbers changed very little, since those artefacts were scattered over the world.

## What this does not show
- One-minute data hides short offsets: a jump needs more than about 31 km per step. The ring check never fired on real data.
- The suspected flag finds odd tracks. It cannot say who caused them or whether the aircraft's navigation was misled.
- The Eastern Mediterranean cluster flags (856) include aircraft that report one spot at the same minute; that may
  be a feature of how a few receivers report, not of spoofing. Not investigated.
- Not tested: spoofing from a source other than these checks, and any effect of the adsb.lol receiver network on the numbers.

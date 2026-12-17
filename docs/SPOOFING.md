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

## Test status
Synthetic tracks with known answers (`tests/test_spoofing.py`): teleports, network-computed positions, speed
mismatch, weather moving every neighbour together, clusters, full and partial rings, and the confident-but-wrong
case. Real data checks are in the next section once they are run.

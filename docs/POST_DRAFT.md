# Draft post (LinkedIn / blog)

*Edit freely. Replace [LIVE LINK] once the app is deployed. Attach `docs/img/hotspots.gif`.*

---

**I used airplanes to map GPS jamming. Here is what worked and what didn't.**

Every airliner broadcasts, several times a second, how much it trusts its own satellite position. That number
(called NACp) normally says "within a few metres". When it suddenly says "I have no idea" for dozens of planes
in the same patch of sky, something is drowning out the satellite signals.

I wanted to learn GNSS properly, so I built a pipeline on top of that idea. GPSJAM does the basic map well. I added
three things:

1. **Noise filtering.** Some aircraft report bad accuracy everywhere because of a broken receiver, not jamming.
   I compare each plane with the other planes in the same hexagon and hour, and drop the ones that are bad while
   their neighbours are fine. On one day that removed 765 of 55,482 aircraft and cut red hexagons by 21%
   worldwide, but only 5% in the Baltic, where the jamming is real.
2. **New-event detection.** A statistical test against each hexagon's own past week, and an Isolation Forest as a
   second opinion. The surprise: the ML model did not beat the simple statistic. At the same alert volume it
   tied it, and the two agree on only 18% of what they flag. I kept both and mark events "confirmed by both".
3. **Jammer location with error bars.** A plane at 10,000 m sees a ground transmitter from much farther away than
   a plane at 3,000 m, so the altitude where planes start to be affected says something about distance. A
   likelihood model on that gets within about 2 km on simulated jammers, versus 114 km for a naive average.

What it found over 12-22 June 2025: the usual suspects (Baltic, Black Sea, eastern Mediterranean) and a large
new cluster over the Strait of Hormuz from 16 June, 14 hexagons wide.

**What I'd want you to know before you trust it:**
- There is no ground truth. These are model outputs, not confirmed jammer positions.
- On a real case near Kaliningrad my estimate landed about 50 km from where I expected, because several
  jammers break the model's one-source assumption.
- Coverage comes from volunteer receivers, so "no red" over an ocean or a closed airspace means "no data".
- ADS-B has one number per plane. It can show GNSS-band interference, but it cannot tell GPS from Galileo or
  BeiDou, because they share the same frequency band and the plane reports a single fused value.

The app loads from a 0.35 MB precomputed file and has a day slider, event list and jammer circles: [LIVE LINK]
Code, data sources and a learning log: https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B

Data: adsb.lol (ODbL). Idea: GPSJAM by John Wiseman.

#GNSS #ADSB #DataScience #Aviation #PNT

---

## Shorter version (about 600 characters)

Planes broadcast how much they trust their GPS position. When dozens report "no idea" in the same area, something
is jamming satellite navigation. I built a pipeline that filters faulty transponders, flags new jamming events
and estimates the jammer's location with an uncertainty radius. The ML model did not beat the simple statistic,
and I kept both. Candidate events over 12-22 June 2025 include a large cluster near the Strait of Hormuz. No
ground truth, so treat it as a map of suspicion. [LIVE LINK]

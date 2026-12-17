"""Streamlit demo: where is GNSS-band interference around the world, seen through ADS-B?

Reads only the tiny precomputed files in data/demo/ (built by gnssjam.build_demo), so it starts instantly.
Run:  streamlit run app/streamlit_app.py
"""

import json
import sys
from datetime import date
from pathlib import Path

import h3
import pandas as pd
import pydeck as pdk
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))  # gnssjam is not installed on the host
from gnssjam import coverage  # noqa: E402  (needs only h3)

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"
st.set_page_config(page_title="GNSS jamming from ADS-B", page_icon="📡", layout="wide")


@st.cache_data
def load():
    hexes = pd.read_parquet(DEMO / "hexes.parquet")
    events = pd.read_parquet(DEMO / "events.parquet")
    jam = pd.read_parquet(DEMO / "jammers.parquet")
    cov = pd.read_parquet(DEMO / "coverage.parquet")
    meta = json.loads((DEMO / "meta.json").read_text())
    return hexes, events, jam, meta, cov


@st.cache_data
def load_spoofing():
    p = DEMO / "spoofing.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame(columns=["day", "hex", "n_flagged", "n_aircraft"])


@st.cache_data
def no_coverage_lines(day):
    """Hatch lines for areas where nothing at all was heard on this day."""
    hexes, _, _, _, cov = load()
    data = set(hexes.loc[hexes["day"] == day, "hex"])
    data.update(cov.loc[cov["day"] == day, "hex"])
    # very large compacted cells are split again so the hatching keeps an even density
    cells = [k for c in coverage.uncovered_cells(data)
             for k in (h3.cell_to_children(c, 2) if h3.get_resolution(c) < 2 else [c])]
    return pd.DataFrame([{"a": a, "b": b} for c in cells for a, b in coverage.hatch_segments(c)])


hexes, events, jam, meta, cov = load()
days = sorted(hexes["day"].unique())

st.title("📡 Where is satellite navigation being jammed?")
st.markdown(
    "Aircraft broadcast how much they trust their GNSS position (ADS-B **NACp**). When many aircraft in one area "
    "report degraded accuracy at the same time, **GNSS-band interference** (GPS L1, Galileo E1, BeiDou B1C ...) is "
    "the likely cause. ADS-B cannot tell which constellation is affected."
)

def swatch(css, text):
    return f'<div style="margin:2px 0"><span style="display:inline-block;width:14px;height:14px;margin-right:8px;'\
           f'vertical-align:-2px;background:{css}"></span>{text}</div>'


LEGEND = "".join([
    swatch("repeating-linear-gradient(45deg,#6b737d 0 2px,#1b2027 2px 5px)", "No coverage (hatched, or blank)"),
    swatch("#a9b0b8", "Too few aircraft to judge"),
    swatch("#2e8b57", "Clean: at most 2% degraded"),
    swatch("#e0a81e", "Degraded: 2-10% of aircraft"),
    swatch("#d9483b", "Degraded: over 10%"),
    swatch("#8e5bd0", "Suspected spoofing (separate layer)"),
])

with st.sidebar:
    st.header("Controls")
    day = st.select_slider("Day (UTC)", options=days, value=date(2025, 6, 15), format_func=lambda d: d.strftime("%d %b %Y"))
    show_cov = st.checkbox("Coverage (where we could judge at all)", True)
    show_hex = st.checkbox("Degraded hexes", True)
    show_events = st.checkbox("Detected new events (outlined)", True)
    show_jam = st.checkbox("Jammer estimates + uncertainty", True)
    show_spoof = st.checkbox("Suspected spoofing (separate layer)", True)
    only_confirmed = st.checkbox("Only events confirmed by ML too", False)
    st.markdown(LEGEND, unsafe_allow_html=True)

# ---- data for the chosen day
day_hex = hexes[hexes["day"] == day]
ev = events[(events["start"] <= day) & (events["end"] >= day)]
if only_confirmed:
    ev = ev[ev["confirmed_by_ml"]]
ev_hexes = {h for s in ev["hexes"] for h in json.loads(s)}
day_hex = day_hex.assign(is_event=day_hex["hex"].isin(ev_hexes))
colour = {"red": [217, 72, 59, 210], "yellow": [224, 168, 30, 200]}
day_hex["fill"] = day_hex["cls"].map(colour)
day_hex["line"] = day_hex["is_event"].map({True: [255, 255, 255, 255], False: [0, 0, 0, 0]})
day_hex["pct_txt"] = day_hex["pct_bad"].round(1).astype(str)

layers = []
if show_cov:
    layers.append(pdk.Layer("LineLayer", no_coverage_lines(day), get_source_position="a", get_target_position="b",
                            get_color=[120, 128, 138, 130], get_width=1, width_min_pixels=1))
    day_cov = cov[cov["day"] == day]
    for name, fill in (("too_few", [169, 176, 184, 110]), ("clean", [46, 139, 87, 110])):
        layers.append(pdk.Layer("H3HexagonLayer", day_cov[day_cov["state"] == name][["hex"]], get_hexagon="hex",
                                get_fill_color=fill, stroked=False, extruded=False))
if show_hex:
    layers.append(pdk.Layer(
        "H3HexagonLayer", day_hex[["hex", "fill", "line", "pct_txt", "n_aircraft", "is_event"]],
        get_hexagon="hex", get_fill_color="fill", get_line_color="line" if show_events else [0, 0, 0, 0],
        line_width_min_pixels=2, stroked=True, filled=True, extruded=False, pickable=True,
    ))
if show_jam and len(jam):
    j = jam.copy()
    j["radius_m"] = j["radius_km"] * 1000
    j["tip"] = j.apply(lambda r: f"{r['label']}: ({r['lat']:.2f}, {r['lon']:.2f}) ± {r['radius_km']:.0f} km", axis=1)
    layers.append(pdk.Layer("ScatterplotLayer", j, get_position=["lon", "lat"], get_radius="radius_m",
                            get_fill_color=[52, 152, 219, 50], get_line_color=[52, 152, 219, 255],
                            stroked=True, line_width_min_pixels=2, pickable=True))
    layers.append(pdk.Layer("ScatterplotLayer", j, get_position=["lon", "lat"], get_radius=4000,
                            radius_min_pixels=4, get_fill_color=[255, 255, 255, 255], pickable=True))

if show_spoof:
    sp = load_spoofing()
    sp = sp[pd.to_datetime(sp["day"]).dt.date == day]
    if len(sp):
        layers.append(pdk.Layer("H3HexagonLayer", sp[["hex"]], get_hexagon="hex", get_fill_color=[142, 91, 208, 170],
                                get_line_color=[142, 91, 208, 255], stroked=True, line_width_min_pixels=2, filled=True, extruded=False))

tooltip = {"html": "<b>{pct_txt}%</b> of {n_aircraft} aircraft degraded<br/>{tip}", "style": {"color": "white"}}
view = pdk.ViewState(latitude=40, longitude=35, zoom=3.2)
st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_style="dark", tooltip=tooltip), use_container_width=True)

c1, c2, c3 = st.columns(3)
c1.metric("Red hexes", int((day_hex["cls"] == "red").sum()))
c2.metric("Yellow hexes", int((day_hex["cls"] == "yellow").sum()))
c3.metric("Active new events", len(ev))

left, right = st.columns([3, 2])
with left:
    st.subheader(f"Detected events active on {day:%d %b %Y}")
    if len(ev):
        t = ev.sort_values("aircraft", ascending=False)[
            ["id", "start", "end", "n_hexes", "peak_pct", "aircraft", "lat", "lon", "confirmed_by_ml"]
        ].rename(columns={"n_hexes": "hexes", "peak_pct": "peak %", "confirmed_by_ml": "ML agrees"})
        st.dataframe(t.round(1), hide_index=True, use_container_width=True)
    else:
        st.info("No new event active on this day. Persistently jammed areas are not 'new events'; they show as hexes.")
with right:
    st.subheader("Jammer location estimates")
    t = jam.assign(**{"±km": jam["radius_km"].round(0)}).sort_values("radius_km")[["label", "day", "lat", "lon", "±km"]]
    st.dataframe(t.round(2), hide_index=True, use_container_width=True)
    st.caption("Circle = 95% likelihood region under a one-source, line-of-sight model. Wide circles mean the data "
               "do not pin the source down.")

with st.expander("How to read this, and limits"):
    st.markdown(
        f"""
- **Data:** {meta['source']}. Resolution-{meta['h3_resolution']} H3 hexagons; an aircraft is *degraded* if NACp < {meta['degraded_nacp_below']}.
- **Events** are hexes much worse than their own previous 7 days (robust z-score), merged across neighbours; 'ML agrees' = an Isolation Forest also flagged them.
- **No data is not no jamming:** coverage depends on volunteer receivers and open airspace.
- **Candidates, not confirmed:** events and locations are model output, not verified against official sources.
- ADS-B has one integrity value per aircraft, so we cannot say *which* constellation is affected.
"""
    )
st.caption("Credit: idea after [GPSJAM](https://gpsjam.org) by John Wiseman. Data © adsb.lol contributors, ODbL 1.0.")

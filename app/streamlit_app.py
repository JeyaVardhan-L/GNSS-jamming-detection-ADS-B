"""Streamlit demo: where is GNSS-band interference around the world, seen through ADS-B?

Reads only the tiny precomputed files in data/demo/ (built by gnssjam.build_demo), so it starts instantly.
Run:  streamlit run app/streamlit_app.py
"""

import json
from datetime import date
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo"
st.set_page_config(page_title="GNSS jamming from ADS-B", page_icon="📡", layout="wide")


@st.cache_data
def load():
    hexes = pd.read_parquet(DEMO / "hexes.parquet")
    events = pd.read_parquet(DEMO / "events.parquet")
    jam = pd.read_parquet(DEMO / "jammers.parquet")
    meta = json.loads((DEMO / "meta.json").read_text())
    return hexes, events, jam, meta


hexes, events, jam, meta = load()
days = sorted(hexes["day"].unique())

st.title("📡 Where is satellite navigation being jammed?")
st.markdown(
    "Aircraft broadcast how much they trust their GNSS position (ADS-B **NACp**). When many aircraft in one area "
    "report degraded accuracy at the same time, **GNSS-band interference** (GPS L1, Galileo E1, BeiDou B1C ...) is "
    "the likely cause. ADS-B cannot tell which constellation is affected."
)

with st.sidebar:
    st.header("Controls")
    day = st.select_slider("Day (UTC)", options=days, value=date(2025, 6, 15), format_func=lambda d: d.strftime("%d %b %Y"))
    show_hex = st.checkbox("Hotspot hexes", True)
    show_events = st.checkbox("Detected new events (outlined)", True)
    show_jam = st.checkbox("Jammer estimates + uncertainty", True)
    only_confirmed = st.checkbox("Only events confirmed by ML too", False)
    st.caption("Colour: yellow = 2-10% of aircraft degraded, red = over 10% (gpsjam-style classes). "
               "Hexes with fewer than 5 aircraft are hidden.")

# ---- data for the chosen day
day_hex = hexes[hexes["day"] == day]
ev = events[(events["start"] <= day) & (events["end"] >= day)]
if only_confirmed:
    ev = ev[ev["confirmed_by_ml"]]
ev_hexes = {h for s in ev["hexes"] for h in json.loads(s)}
day_hex = day_hex.assign(is_event=day_hex["hex"].isin(ev_hexes))
colour = {"red": [231, 76, 60, 190], "yellow": [241, 196, 15, 170]}
day_hex["fill"] = day_hex["cls"].map(colour)
day_hex["line"] = day_hex["is_event"].map({True: [255, 255, 255, 255], False: [0, 0, 0, 0]})
day_hex["pct_txt"] = day_hex["pct_bad"].round(1).astype(str)

layers = []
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

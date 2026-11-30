"""Streamlit dashboard for Surplus Food Redistribution Matching (MoFPI)."""

import pandas as pd
import streamlit as st

from agents import dispatch_agent_summary, intake_agent_parse
from data import SAMPLE_DONORS, SAMPLE_NGOS
from optimizer import match_donors_to_ngos, optimize_pickup_route

st.set_page_config(page_title="Surplus Food Rescue AI", layout="wide")
st.title("Surplus Food Redistribution Matching (MoFPI)")
st.caption("Powered by Gemini Multi-Agent System + OR-Tools + Streamlit")

if "donors" not in st.session_state:
    st.session_state.donors = list(SAMPLE_DONORS)

with st.sidebar:
    st.header("Settings")
    api_key = st.text_input("Gemini API Key (Optional for Demo)", type="password")
    st.info("If no API key is entered, the app runs safely in built-in fallback mode.")

tab1, tab2, tab3 = st.tabs(
    ["1. Add Surplus Food (AI Intake)", "2. Matching & Pickup Route", "3. Waste-Avoided Counter"]
)

with tab1:
    st.subheader("Agent 1: Natural Language Food Intake")
    donor_name = st.text_input("Donor / Kitchen Name", "LPU Boys Hostel BH-1 Mess")
    raw_msg = st.text_area(
        "Describe the surplus food in plain text:",
        "50 plate veg biryani aur raita bacha hai, 1 ghante pehle bana tha, jaldi pickup chahiye",
    )
    col_lat, col_lon, col_hr = st.columns(3)
    with col_lat:
        donor_lat = st.number_input("Latitude", value=31.2536, format="%.4f")
    with col_lon:
        donor_lon = st.number_input("Longitude", value=75.7037, format="%.4f")
    with col_hr:
        avail_hr = st.slider("Pickup available till (24-hr)", 12, 23, 20)

    if st.button("Analyze with AI & Add Donor"):
        parsed = intake_agent_parse(raw_msg, api_key)
        new_donor = {
            "id": f"DONOR_{len(st.session_state.donors) + 1}",
            "name": donor_name,
            "food": parsed.get("food", "Cooked Food"),
            "qty_kg": float(parsed.get("qty_kg", 15)),
            "shelf_life_hrs": float(parsed.get("shelf_life_hrs", 2.5)),
            "available_till_hr": avail_hr,
            "lat": donor_lat,
            "lon": donor_lon,
        }
        st.session_state.donors.append(new_donor)
        st.success(
            f"AI Extracted & Added: {new_donor['qty_kg']} kg | Shelf-life: {new_donor['shelf_life_hrs']} hrs"
        )
        st.json(parsed)

    st.write("### Active Donors")
    st.dataframe(
        pd.DataFrame(st.session_state.donors)[
            ["name", "food", "qty_kg", "shelf_life_hrs", "available_till_hr"]
        ],
        use_container_width=True,
    )

matches = match_donors_to_ngos(st.session_state.donors, SAMPLE_NGOS)

stops = []
seen = set()
for m in matches:
    for loc in (m["donor"], m["ngo"]):
        if loc["id"] not in seen:
            stops.append({"name": loc["name"], "lat": loc["lat"], "lon": loc["lon"]})
            seen.add(loc["id"])

ordered_route, total_route_km = optimize_pickup_route(stops)

with tab2:
    st.subheader("Agent 2 (OR-Tools) + Agent 3 (Dispatch)")
    if matches:
        match_rows = [
            {
                "Donor": m["donor"]["name"],
                "Food": m["donor"]["food"],
                "Matched NGO": m["ngo"]["name"],
                "Food Sent (kg)": m["allocated_kg"],
                "Distance (km)": m["distance_km"],
                "ETA (mins)": m["eta_mins"],
            }
            for m in matches
        ]
        st.dataframe(pd.DataFrame(match_rows), use_container_width=True)

        col_a, col_b = st.columns(2)
        with col_a:
            st.write("#### Optimized Pickup Sequence")
            for idx, stop in enumerate(ordered_route, 1):
                st.write(f"**Stop {idx}:** {stop['name']}")
            st.metric("Total Route Distance", f"{total_route_km} km")

        with col_b:
            st.write("#### Locations Map")
            map_df = pd.DataFrame(stops)[["lat", "lon"]]
            st.map(map_df)

        st.divider()
        st.write("#### Agent 3: AI Dispatch Alert")
        if st.button("Generate Dispatch Alert"):
            st.markdown(dispatch_agent_summary(matches, total_route_km, api_key))
    else:
        st.warning("No valid match found under current constraints.")

with tab3:
    st.subheader("Live Social Impact & Waste-Avoided Counter")
    total_kg = sum(m["allocated_kg"] for m in matches)
    total_meals = int(total_kg * 2.5)
    co2_saved = round(total_kg * 2.5, 1)

    c1, c2, c3 = st.columns(3)
    c1.metric("Food Waste Avoided", f"{total_kg:.1f} kg")
    c2.metric("Meals Served", f"{total_meals} meals")
    c3.metric("CO2 Emissions Saved", f"{co2_saved} kg")

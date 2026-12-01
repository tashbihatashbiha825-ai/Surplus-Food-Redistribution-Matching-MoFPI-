"""Streamlit dashboard for Surplus Food Redistribution Matching (MoFPI)."""

import pandas as pd
import pydeck as pdk
import streamlit as st

from agents import dispatch_agent_summary, intake_agent_parse
from data import SAMPLE_DONORS, SAMPLE_NGOS
from optimizer import match_donors_to_ngos, optimize_pickup_route

st.set_page_config(page_title="Surplus Food Rescue AI", layout="wide")
st.title("Surplus Food Redistribution Matching (MoFPI)")
st.caption("Gemini Multi-Agent System + Google OR-Tools Optimization + Streamlit")

if "donors" not in st.session_state:
    st.session_state.donors = list(SAMPLE_DONORS)
if "ngos" not in st.session_state:
    st.session_state.ngos = list(SAMPLE_NGOS)

with st.sidebar:
    st.header("System Settings")
    api_key = st.text_input("Gemini API Key (Optional for Demo)", type="password")
    if api_key.strip():
        st.success("AI Mode: Gemini 2.5 Flash Active")
    else:
        st.info("AI Mode: Offline Fallback Active")

    avg_speed = st.slider("Pickup Vehicle Speed (km/h)", 10, 50, 25)
    if st.button("Reset Sample Data"):
        st.session_state.donors = list(SAMPLE_DONORS)
        st.session_state.ngos = list(SAMPLE_NGOS)
        st.rerun()

matches, unmatched = match_donors_to_ngos(
    st.session_state.donors, st.session_state.ngos, avg_speed_kmph=avg_speed
)

stops = []
seen = set()
for m in matches:
    for loc, role in ((m["donor"], "Donor"), (m["ngo"], "NGO")):
        if loc["id"] not in seen:
            stops.append(
                {
                    "id": loc["id"],
                    "name": loc["name"],
                    "role": role,
                    "lat": loc["lat"],
                    "lon": loc["lon"],
                    "color": [255, 140, 0, 220] if role == "Donor" else [34, 197, 94, 220],
                }
            )
            seen.add(loc["id"])

ordered_route, total_route_km = optimize_pickup_route(stops)

total_kg = round(sum(m["allocated_kg"] for m in matches), 1)
total_meals = int(total_kg * 2.5)
co2_saved = round(total_kg * 2.5, 1)

# Top Live KPI Banner
k1, k2, k3, k4 = st.columns(4)
k1.metric("Food Rescued", f"{total_kg:.1f} kg")
k2.metric("Meals Served", f"{total_meals}")
k3.metric("CO2 Avoided", f"{co2_saved} kg")
k4.metric("Optimized Route", f"{total_route_km} km")

tab1, tab2, tab3 = st.tabs(
    [
        "1. Intake & NGOs (Agent 1)",
        "2. Matching, Route & Map (Agent 2 & 3)",
        "3. Impact & Analytics",
    ]
)

with tab1:
    col_donor, col_ngo = st.columns(2)

    with col_donor:
        st.subheader("Agent 1: Natural Language Food Intake")
        donor_name = st.text_input("Donor / Kitchen Name", "LPU Boys Hostel BH-1 Mess")
        raw_msg = st.text_area(
            "Describe surplus food (English or Hinglish):",
            "50 plate veg biryani aur paneer bacha hai, 1 ghante pehle bana tha, jaldi pickup chahiye",
        )
        c_lat, c_lon, c_hr = st.columns(3)
        with c_lat:
            donor_lat = st.number_input("Donor Lat", value=31.2536, format="%.4f")
        with c_lon:
            donor_lon = st.number_input("Donor Lon", value=75.7037, format="%.4f")
        with c_hr:
            avail_hr = st.slider("Available till (24-hr)", 12, 23, 20)

        if st.button("Analyze with AI & Add Donor", type="primary"):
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
                f"[{parsed.get('engine', 'AI')}] Added {new_donor['qty_kg']} kg | Shelf-life: {new_donor['shelf_life_hrs']} hrs"
            )
            st.json(parsed)

    with col_ngo:
        st.subheader("Register / Add NGO Partner")
        ngo_name = st.text_input("NGO Name", "Sarbat Da Bhala Kitchen (Phagwara)")
        n_lat, n_lon = st.columns(2)
        with n_lat:
            ngo_lat = st.number_input("NGO Lat", value=31.2350, format="%.4f")
        with n_lon:
            ngo_lon = st.number_input("NGO Lon", value=75.7550, format="%.4f")
        n_cap, n_hr = st.columns(2)
        with n_cap:
            ngo_cap = st.number_input("Capacity (kg)", min_value=5.0, max_value=500.0, value=30.0)
        with n_hr:
            ngo_open = st.slider("Open till (24-hr)", 12, 23, 22)

        if st.button("Add NGO Partner"):
            st.session_state.ngos.append(
                {
                    "id": f"NGO_{len(st.session_state.ngos) + 1}",
                    "name": ngo_name,
                    "lat": ngo_lat,
                    "lon": ngo_lon,
                    "capacity_kg": float(ngo_cap),
                    "open_till_hr": ngo_open,
                }
            )
            st.success(f"Added NGO: {ngo_name}")

    st.divider()
    t1, t2 = st.columns(2)
    with t1:
        st.write("#### Active Donors")
        st.dataframe(
            pd.DataFrame(st.session_state.donors)[
                ["name", "food", "qty_kg", "shelf_life_hrs", "available_till_hr"]
            ],
            use_container_width=True,
        )
    with t2:
        st.write("#### Active NGOs")
        st.dataframe(
            pd.DataFrame(st.session_state.ngos)[["name", "capacity_kg", "open_till_hr"]],
            use_container_width=True,
        )

with tab2:
    st.subheader("Multi-Agent Pipeline Trace")
    a1, a2, a3 = st.columns(3)
    a1.info(f"**Agent 1 (Intake):** {len(st.session_state.donors)} donors parsed & validated")
    a2.success(f"**Agent 2 (OR-Tools):** {len(matches)} optimal matches | {total_route_km} km route")
    a3.warning(f"**Agent 3 (Dispatch):** {len(unmatched)} at-risk/unmatched alert(s)")

    if matches:
        st.write("#### Optimal Donor → NGO Matching")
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

        col_seq, col_map = st.columns([1, 2])
        with col_seq:
            st.write("#### Optimized Pickup Sequence")
            for idx, stop in enumerate(ordered_route, 1):
                badge = "🟠 Donor" if stop["role"] == "Donor" else "🟢 NGO"
                st.write(f"**Stop {idx}** ({badge}): {stop['name']}")
            st.metric("Total Route Distance", f"{total_route_km} km")

        with col_map:
            st.write("#### Live Pickup Route Map (Orange = Donor, Green = NGO)")
            try:
                stops_df = pd.DataFrame(ordered_route)
                path_coords = [[s["lon"], s["lat"]] for s in ordered_route]
                path_df = pd.DataFrame([{"name": "Optimized Pickup Route", "path": path_coords}])

                scatter_layer = pdk.Layer(
                    "ScatterplotLayer",
                    data=stops_df,
                    get_position="[lon, lat]",
                    get_color="color",
                    get_radius=450,
                    pickable=True,
                )
                path_layer = pdk.Layer(
                    "PathLayer",
                    data=path_df,
                    get_path="path",
                    get_color=[37, 99, 235],
                    width_scale=20,
                    width_min_pixels=4,
                )
                view_state = pdk.ViewState(
                    latitude=float(stops_df["lat"].mean()),
                    longitude=float(stops_df["lon"].mean()),
                    zoom=11,
                    pitch=20,
                )
                st.pydeck_chart(
                    pdk.Deck(
                        layers=[path_layer, scatter_layer],
                        initial_view_state=view_state,
                        tooltip={"text": "{role}: {name}"},
                    )
                )
            except Exception:
                st.map(pd.DataFrame(stops)[["lat", "lon"]])
    else:
        st.warning("No valid match found under current constraints.")

    if unmatched:
        st.divider()
        st.write("#### Constraint Diagnostics: Unmatched / At-Risk Food")
        st.dataframe(pd.DataFrame(unmatched), use_container_width=True)

    st.divider()
    st.write("#### Agent 3: AI Coordinator & Driver Dispatch Alert")
    dispatch_sig = (len(matches), total_kg, total_route_km, len(unmatched), api_key.strip())
    if st.session_state.get("dispatch_sig") != dispatch_sig or st.button("Regenerate Dispatch Alert"):
        st.session_state.dispatch_text = dispatch_agent_summary(
            matches, unmatched, total_route_km, api_key
        )
        st.session_state.dispatch_sig = dispatch_sig
    st.markdown(st.session_state.dispatch_text)

with tab3:
    st.subheader("Social Impact & Redistribution Analytics")
    if matches:
        ngo_totals = {}
        for m in matches:
            ngo_name_key = m["ngo"]["name"]
            ngo_totals[ngo_name_key] = ngo_totals.get(ngo_name_key, 0.0) + m["allocated_kg"]

        chart_df = pd.DataFrame(
            [{"NGO": k, "Food Delivered (kg)": v} for k, v in ngo_totals.items()]
        ).set_index("NGO")

        c_left, c_right = st.columns(2)
        with c_left:
            st.write("#### Food Delivered per NGO (kg)")
            st.bar_chart(chart_df)
        with c_right:
            st.write("#### Donor Allocation Status (kg)")
            donor_status = []
            unmatched_map = {u["donor_name"]: u["unmatched_kg"] for u in unmatched}
            for d in st.session_state.donors:
                u_kg = unmatched_map.get(d["name"], 0.0)
                donor_status.append(
                    {
                        "Donor": d["name"],
                        "Rescued (kg)": round(d["qty_kg"] - u_kg, 1),
                        "Unmatched (kg)": u_kg,
                    }
                )
            st.bar_chart(pd.DataFrame(donor_status).set_index("Donor"))
    else:
        st.info("Add donors and NGOs to generate impact analytics.")

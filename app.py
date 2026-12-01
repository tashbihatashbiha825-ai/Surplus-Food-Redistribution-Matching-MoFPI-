"""Streamlit working platform for Surplus Food Redistribution Matching (MoFPI)."""

import pandas as pd
import pydeck as pdk
import streamlit as st

try:
    from streamlit_geolocation import streamlit_geolocation
    GEOLOCATION_AVAILABLE = True
except ImportError:
    GEOLOCATION_AVAILABLE = False

from agents import build_ngo_alert_message, dispatch_agent_summary, intake_agent_parse
from db import (
    add_donor,
    add_ngo,
    clear_all_data,
    confirm_delivery,
    delete_donor,
    delete_ngo,
    get_donors,
    get_ngos,
    get_notifications,
    init_db,
    log_notification,
    reset_to_sample_data,
)
from geocoder import geocode_address, reverse_geocode
from notifier import build_google_maps_route_url, build_whatsapp_link, send_email_notification
from optimizer import match_donors_to_ngos, optimize_pickup_route

st.set_page_config(page_title="Surplus Food Rescue AI", layout="wide")
init_db(seed_if_empty=True)

st.title("Surplus Food Redistribution Matching (MoFPI)")
st.caption("Working Platform: Live GPS / Address Geocoding + OR-Tools + Gemini AI + Real NGO Alerts")

with st.sidebar:
    st.header("System Settings")
    api_key = st.text_input("Gemini API Key (Optional)", type="password")
    if api_key.strip():
        st.success("AI Mode: Gemini 2.5 Flash Active")
    else:
        st.info("AI Mode: Offline Rule Engine Active")

    avg_speed = st.slider("Pickup Vehicle Speed (km/h)", 10, 50, 25)

    st.divider()
    st.subheader("Live Email Notifications (Optional)")
    sender_email = st.text_input("Sender Gmail", placeholder="yourname@gmail.com")
    app_password = st.text_input("Gmail App Password", type="password", placeholder="16-char app password")
    st.caption("Used to send real emails directly to matched NGOs.")

    st.divider()
    st.subheader("Database Controls")
    c_reset, c_clear = st.columns(2)
    with c_reset:
        if st.button("Load Sample"):
            reset_to_sample_data()
            st.rerun()
    with c_clear:
        if st.button("Start Empty"):
            clear_all_data()
            st.rerun()

donors = get_donors()
ngos = get_ngos()
notifications = get_notifications()

matches, unmatched = match_donors_to_ngos(donors, ngos, avg_speed_kmph=avg_speed)

stops = []
seen = set()
for m in matches:
    for loc, role in ((m["donor"], "Donor"), (m["ngo"], "NGO")):
        if loc["id"] not in seen:
            stops.append(
                {
                    "id": loc["id"],
                    "name": loc["name"],
                    "address": loc.get("address", ""),
                    "role": role,
                    "lat": loc["lat"],
                    "lon": loc["lon"],
                    "color": [255, 140, 0, 220] if role == "Donor" else [34, 197, 94, 220],
                }
            )
            seen.add(loc["id"])

ordered_route, total_route_km = optimize_pickup_route(stops)

total_kg = round(sum(m["allocated_kg"] for m in matches), 1)
confirmed_kg = round(sum(n["allocated_kg"] for n in notifications if n["confirmed"] == 1), 1)
total_meals = int(total_kg * 2.5)
co2_saved = round(total_kg * 2.5, 1)

# Top Live KPI Banner
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Food Matched", f"{total_kg:.1f} kg")
k2.metric("Delivered & Confirmed", f"{confirmed_kg:.1f} kg")
k3.metric("Meals Served", f"{total_meals}")
k4.metric("CO2 Avoided", f"{co2_saved} kg")
k5.metric("Optimized Route", f"{total_route_km} km")

tab1, tab2, tab3 = st.tabs(
    [
        "1. Add Surplus Food & NGOs",
        "2. Matching, Route & Notify NGOs",
        "3. NGO Inbox & Impact Analytics",
    ]
)

with tab1:
    # Live Browser GPS Detector (shared cleanly for both Donor & NGO forms)
    with st.container(border=True):
        gps_col1, gps_col2 = st.columns([1, 3])
        with gps_col1:
            st.write("**Use My Current GPS Location**")
            if GEOLOCATION_AVAILABLE:
                loc_data = streamlit_geolocation()
                if loc_data and loc_data.get("latitude") and loc_data.get("longitude"):
                    c_lat = float(loc_data["latitude"])
                    c_lon = float(loc_data["longitude"])
                    if st.session_state.get("gps_coords") != (c_lat, c_lon):
                        st.session_state["gps_coords"] = (c_lat, c_lon)
                        st.session_state["gps_address"] = reverse_geocode(c_lat, c_lon)
            else:
                st.caption("Install `streamlit-geolocation` to enable 1-click browser GPS.")
        with gps_col2:
            if st.session_state.get("gps_coords"):
                st.success(f"Current Location Ready: {st.session_state.get('gps_address')}")
                st.caption("Tick 'Use Detected Current Location' below in Donor or NGO form.")
            else:
                st.info("Click the GPS button on the left (and Allow browser location) to auto-detect your current location, or simply type any address below.")

    col_donor, col_ngo = st.columns(2)

    with col_donor:
        st.subheader("Add Surplus Food (Donor)")
        donor_name = st.text_input("Kitchen / Event / Hostel Name", placeholder="e.g., LPU Boys Hostel BH-1 Mess")
        use_gps_donor = st.checkbox(
            "Use Detected Current Location (Donor)",
            disabled=not bool(st.session_state.get("gps_coords")),
        )
        if use_gps_donor and st.session_state.get("gps_address"):
            donor_address = st.session_state["gps_address"]
            st.text_input("Pickup Address (Auto-Detected)", value=donor_address, disabled=True)
        else:
            donor_address = st.text_input(
                "Pickup Address / Landmark",
                placeholder="e.g., Lovely Professional University, Phagwara",
            )

        raw_msg = st.text_area(
            "Describe Surplus Food (English or Hinglish):",
            placeholder="e.g., 50 plate veg biryani aur paneer bacha hai, 1 ghante pehle bana tha",
        )
        d_cat, d_hygiene = st.columns(2)
        with d_cat:
            diet_type = st.selectbox("Food Category", ["Veg", "Non-Veg", "Packaged / Dry"])
        with d_hygiene:
            hygienic = st.checkbox("Fresh & Hygienically Packed (FSSAI Ready)", value=True)

        col_hr, col_override = st.columns(2)
        with col_hr:
            avail_hr = st.slider("Available till (24-hr)", 12, 23, 20)
        with col_override:
            manual_kg = st.number_input("Exact Weight kg (0 = Auto-detect by AI)", min_value=0.0, value=0.0, step=1.0)

        if st.button("Locate, Analyze & Add Donor", type="primary"):
            if not donor_name.strip() or not raw_msg.strip():
                st.error("Please enter both Kitchen Name and Food Description.")
            else:
                if use_gps_donor and st.session_state.get("gps_coords"):
                    lat, lon = st.session_state["gps_coords"]
                    resolved = st.session_state.get("gps_address", "Current Location")
                else:
                    with st.spinner("Resolving pickup address & running Agent 1..."):
                        lat, lon, resolved = geocode_address(donor_address)

                if lat is None:
                    st.error(resolved)
                else:
                    parsed = intake_agent_parse(raw_msg, api_key)
                    final_kg = manual_kg if manual_kg > 0 else float(parsed.get("qty_kg", 15))
                    hygiene_tag = " | FSSAI-Packed" if hygienic else ""
                    food_label = f"[{diet_type}{hygiene_tag}] {parsed.get('food', 'Cooked Food')}"
                    new_donor = {
                        "id": f"DONOR_{int(pd.Timestamp.now().timestamp() * 1000)}",
                        "name": donor_name.strip(),
                        "address": donor_address.strip(),
                        "food": food_label,
                        "qty_kg": round(final_kg, 1),
                        "shelf_life_hrs": float(parsed.get("shelf_life_hrs", 2.5)),
                        "available_till_hr": avail_hr,
                        "lat": lat,
                        "lon": lon,
                    }
                    add_donor(new_donor)
                    st.success(
                        f"Added {new_donor['name']} ({new_donor['qty_kg']} kg, Shelf-life {new_donor['shelf_life_hrs']} hrs) | Location: {resolved}"
                    )
                    st.rerun()

    with col_ngo:
        st.subheader("Register NGO Partner")
        ngo_name = st.text_input("NGO Name", placeholder="e.g., Sarbat Da Bhala Kitchen")
        use_gps_ngo = st.checkbox(
            "Use Detected Current Location (NGO)",
            disabled=not bool(st.session_state.get("gps_coords")),
        )
        if use_gps_ngo and st.session_state.get("gps_address"):
            ngo_address = st.session_state["gps_address"]
            st.text_input("NGO Address (Auto-Detected)", value=ngo_address, disabled=True)
        else:
            ngo_address = st.text_input(
                "NGO Address / City",
                placeholder="e.g., Model Town, Jalandhar",
            )

        n_email, n_phone = st.columns(2)
        with n_email:
            ngo_email = st.text_input("NGO Email (for live alert)", placeholder="ngo@gmail.com")
        with n_phone:
            ngo_phone = st.text_input("NGO WhatsApp Number", placeholder="9876543210")
        n_cap, n_hr = st.columns(2)
        with n_cap:
            ngo_cap = st.number_input("Capacity (kg)", min_value=5.0, max_value=500.0, value=30.0)
        with n_hr:
            ngo_open = st.slider("Open till (24-hr)", 12, 23, 22)

        if st.button("Locate & Register NGO"):
            if not ngo_name.strip():
                st.error("Please enter NGO Name.")
            else:
                if use_gps_ngo and st.session_state.get("gps_coords"):
                    lat, lon = st.session_state["gps_coords"]
                    resolved = st.session_state.get("gps_address", "Current Location")
                else:
                    with st.spinner("Resolving NGO address..."):
                        lat, lon, resolved = geocode_address(ngo_address)

                if lat is None:
                    st.error(resolved)
                else:
                    add_ngo(
                        {
                            "id": f"NGO_{int(pd.Timestamp.now().timestamp() * 1000)}",
                            "name": ngo_name.strip(),
                            "address": ngo_address.strip(),
                            "email": ngo_email.strip() or "not-provided@example.com",
                            "phone": ngo_phone.strip(),
                            "lat": lat,
                            "lon": lon,
                            "capacity_kg": float(ngo_cap),
                            "open_till_hr": ngo_open,
                        }
                    )
                    st.success(f"Registered NGO: {ngo_name} | Location: {resolved}")
                    st.rerun()

    st.divider()
    t1, t2 = st.columns(2)
    with t1:
        st.write(f"#### Active Donors ({len(donors)})")
        if donors:
            st.dataframe(
                pd.DataFrame(donors)[["name", "address", "food", "qty_kg", "shelf_life_hrs", "available_till_hr"]],
                use_container_width=True,
            )
            del_d = st.selectbox("Remove a Donor", ["-- Select --"] + [f"{d['name']} ({d['id']})" for d in donors])
            if del_d != "-- Select --" and st.button("Delete Selected Donor"):
                delete_donor(del_d.split("(")[-1].rstrip(")"))
                st.rerun()
        else:
            st.info("No donors yet. Add one above!")

    with t2:
        st.write(f"#### Active NGOs ({len(ngos)})")
        if ngos:
            st.dataframe(
                pd.DataFrame(ngos)[["name", "address", "email", "phone", "capacity_kg", "open_till_hr"]],
                use_container_width=True,
            )
            del_n = st.selectbox("Remove an NGO", ["-- Select --"] + [f"{n['name']} ({n['id']})" for n in ngos])
            if del_n != "-- Select --" and st.button("Delete Selected NGO"):
                delete_ngo(del_n.split("(")[-1].rstrip(")"))
                st.rerun()
        else:
            st.info("No NGOs registered yet. Add one above!")

with tab2:
    st.subheader("Multi-Agent Pipeline & Live NGO Notification")
    a1, a2, a3 = st.columns(3)
    a1.info(f"**Agent 1 (Intake):** {len(donors)} active donors")
    a2.success(f"**Agent 2 (OR-Tools):** {len(matches)} optimal matches | {total_route_km} km")
    a3.warning(f"**Agent 3 (Alerts):** {len(unmatched)} unmatched batch(es)")

    if matches:
        st.write("#### Optimal Donor → NGO Allocations")
        match_rows = [
            {
                "Donor": m["donor"]["name"],
                "Pickup Address": m["donor"].get("address", ""),
                "Food": m["donor"]["food"],
                "Matched NGO": m["ngo"]["name"],
                "NGO Address": m["ngo"].get("address", ""),
                "Food Sent (kg)": m["allocated_kg"],
                "Distance (km)": m["distance_km"],
                "ETA (mins)": m["eta_mins"],
            }
            for m in matches
        ]
        st.dataframe(pd.DataFrame(match_rows), use_container_width=True)

        st.divider()
        st.write("#### Notify Matched NGOs (Real Email + WhatsApp + In-App Log)")
        if st.button("Send Email Alerts to All Matched NGOs", type="primary"):
            for m in matches:
                msg_text = build_ngo_alert_message(m, api_key)
                ok, info = send_email_notification(
                    sender_email,
                    app_password,
                    m["ngo"].get("email", ""),
                    f"Urgent Food Pickup Alert: {m['allocated_kg']} kg from {m['donor']['name']}",
                    msg_text,
                )
                log_notification(
                    ngo_name=m["ngo"]["name"],
                    recipient=m["ngo"].get("email", ""),
                    channel="Email (SMTP)" if ok else "In-App Alert",
                    status="Email Sent" if ok else info,
                    food_summary=f"{m['donor']['food']} ({m['donor']['name']})",
                    allocated_kg=m["allocated_kg"],
                    message=msg_text,
                )
                if ok:
                    st.success(f"{m['ngo']['name']}: {info}")
                else:
                    st.warning(f"{m['ngo']['name']}: {info} (Logged in NGO Inbox)")

        for idx, m in enumerate(matches):
            ngo_info = m["ngo"]
            with st.expander(
                f"Alert for {ngo_info['name']} — {m['allocated_kg']} kg from {m['donor']['name']} ({m['eta_mins']} mins away)"
            ):
                alert_text = build_ngo_alert_message(m, api_key)
                st.text_area("Notification Message", value=alert_text, height=130, key=f"msg_{idx}")
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Send Email Now", key=f"email_{idx}"):
                        ok, info = send_email_notification(
                            sender_email,
                            app_password,
                            ngo_info.get("email", ""),
                            f"Urgent Food Pickup Alert: {m['allocated_kg']} kg",
                            alert_text,
                        )
                        log_notification(
                            ngo_name=ngo_info["name"],
                            recipient=ngo_info.get("email", ""),
                            channel="Email (SMTP)" if ok else "In-App Alert",
                            status="Email Sent" if ok else info,
                            food_summary=f"{m['donor']['food']} ({m['donor']['name']})",
                            allocated_kg=m["allocated_kg"],
                            message=alert_text,
                        )
                        if ok:
                            st.success(info)
                        else:
                            st.warning(info)
                with b2:
                    wa_url = build_whatsapp_link(ngo_info.get("phone", ""), alert_text)
                    st.link_button("Notify on WhatsApp", wa_url)
                with b3:
                    if st.button("Log In-App Dispatch", key=f"inapp_{idx}"):
                        log_notification(
                            ngo_name=ngo_info["name"],
                            recipient=ngo_info.get("phone") or ngo_info.get("email", "Coordinator"),
                            channel="WhatsApp / In-App",
                            status="Dispatched to NGO",
                            food_summary=f"{m['donor']['food']} ({m['donor']['name']})",
                            allocated_kg=m["allocated_kg"],
                            message=alert_text,
                        )
                        st.success("Dispatched & logged in NGO Inbox!")

        st.divider()
        col_seq, col_map = st.columns([1, 2])
        with col_seq:
            st.write("#### Optimized Pickup Sequence")
            for idx, stop in enumerate(ordered_route, 1):
                badge = "🟠 Donor" if stop["role"] == "Donor" else "🟢 NGO"
                st.write(f"**Stop {idx}** ({badge}): {stop['name']}")
                if stop.get("address"):
                    st.caption(stop["address"])
            st.metric("Total Route Distance", f"{total_route_km} km")
            gmaps_url = build_google_maps_route_url(ordered_route)
            if gmaps_url:
                st.link_button("Open Route in Google Maps", gmaps_url)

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
                        tooltip={"text": "{role}: {name} ({address})"},
                    )
                )
            except Exception:
                st.map(pd.DataFrame(stops)[["lat", "lon"]])
    else:
        st.warning("No valid match found. Add Donors & NGOs in Tab 1 or adjust Vehicle Speed.")

    if unmatched:
        st.divider()
        st.write("#### Constraint Diagnostics: Unmatched / At-Risk Food")
        st.dataframe(pd.DataFrame(unmatched), use_container_width=True)

    st.divider()
    st.write("#### Agent 3: Overall Coordinator Brief")
    dispatch_sig = (len(matches), total_kg, total_route_km, len(unmatched), api_key.strip())
    if st.session_state.get("dispatch_sig") != dispatch_sig or st.button("Regenerate Overall Brief"):
        st.session_state.dispatch_text = dispatch_agent_summary(
            matches, unmatched, total_route_km, api_key
        )
        st.session_state.dispatch_sig = dispatch_sig
    st.markdown(st.session_state.dispatch_text)

with tab3:
    st.subheader("NGO Notification Inbox & Delivery Confirmation")
    if notifications:
        for n in notifications:
            status_icon = "✅" if n["confirmed"] else "📨"
            with st.expander(
                f"{status_icon} {n['created_at']} | {n['ngo_name']} ({n['allocated_kg']} kg) — {n['channel']} | {n['status']}"
            ):
                st.write(f"**Recipient:** {n['recipient']}")
                st.write(f"**Food:** {n['food_summary']}")
                st.text(n["message"])
                if not n["confirmed"]:
                    if st.button("Mark Food Delivered & Confirmed by NGO", key=f"conf_{n['id']}"):
                        confirm_delivery(n["id"])
                        st.rerun()
    else:
        st.info("No notifications sent yet. Go to Tab 2 to notify matched NGOs!")

    st.divider()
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
            for d in donors:
                u_kg = unmatched_map.get(d["name"], 0.0)
                donor_status.append(
                    {
                        "Donor": d["name"],
                        "Rescued (kg)": round(d["qty_kg"] - u_kg, 1),
                        "Unmatched (kg)": u_kg,
                    }
                )
            st.bar_chart(pd.DataFrame(donor_status).set_index("Donor"))

        report_df = pd.DataFrame(
            [
                {
                    "Donor": m["donor"]["name"],
                    "Pickup Address": m["donor"].get("address", ""),
                    "Food": m["donor"]["food"],
                    "Matched NGO": m["ngo"]["name"],
                    "NGO Address": m["ngo"].get("address", ""),
                    "Allocated (kg)": m["allocated_kg"],
                    "Distance (km)": m["distance_km"],
                    "ETA (mins)": m["eta_mins"],
                }
                for m in matches
            ]
        )
        st.download_button(
            "Download Redistribution Report (CSV)",
            data=report_df.to_csv(index=False).encode("utf-8"),
            file_name="food_redistribution_report.csv",
            mime="text/csv",
        )
    else:
        st.info("Add donors and NGOs to generate impact analytics.")

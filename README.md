# Surplus Food Redistribution Matching (MoFPI)

Built for **NEXTGEN AI Hackathon 2026** (School of CSE, LPU) under **Theme 03: AI for Social Impact**.

## Problem
Surplus food from kitchens, hostel messes, and events often spoils before reaching NGOs due to short shelf-life, manual coordination delays, and lack of automated routing and notifications.

## Working Solution (End-to-End Pipeline)
1. **Live GPS & Address Geocoding (`geocoder.py`):** Users can detect their **current browser GPS location** (`streamlit-geolocation` + reverse geocoding) or type any plain address/landmark resolved via **OpenStreetMap Nominatim**.
2. **Agent 1 — Intake & Shelf-Life Agent (`agents.py`):** Uses **Gemini 2.5 Flash** (with rule-based fallback) to extract food items, weight (`kg`), and shelf-life (`hrs`) from natural English/Hinglish text, with Veg/Non-Veg and FSSAI hygiene tags.
3. **Agent 2 — Matching & Route Optimizer (`optimizer.py`):** Uses **Google OR-Tools** (`pywraplp` SCIP + `pywrapcp` RoutingModel) to match donors to NGOs under shelf-life, capacity, distance, and time-window constraints, and sequence pickup stops.
4. **Live NGO Alerts, Google Maps & Analytics (`notifier.py`, `db.py`):** Sends real **Gmail SMTP email alerts**, generates **1-click WhatsApp (`wa.me`) pickup links** and **Google Maps turn-by-turn navigation URLs**, persists records in **SQLite (`food_rescue.db`)**, and exports CSV rescue reports.

## Tech Stack & Libraries
- **Frontend & Maps:** Streamlit, PyDeck, Pandas, `streamlit-geolocation`
- **Optimization:** Google OR-Tools (`pywraplp`, `pywrapcp`)
- **Generative AI:** Google GenAI SDK (`gemini-2.5-flash`)
- **Geocoding, Persistence & Alerts:** OpenStreetMap Nominatim (`requests`), SQLite (`sqlite3`), Gmail SMTP (`smtplib`), WhatsApp & Google Maps deep-links

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

# Surplus Food Redistribution Matching (MoFPI)

Built for **NEXTGEN AI Hackathon 2026** under the **AI for Social Impact** theme.

## Problem
Surplus food from kitchens, hostels, and events often goes to waste before it can reach NGOs in time due to short shelf-life and lack of coordinated pickup routing.

## Solution
A Multi-Agent + Operations Research prototype that:
1. **Intake Agent (Gemini AI):** Extracts food items, estimated weight (kg), and safe shelf-life from natural language donor messages.
2. **Matching & Routing Agent (OR-Tools):** Matches donors to NGOs under shelf-life, quantity, distance, and time-window constraints, and computes an optimized pickup route.
3. **Dispatch & Impact Agent (Gemini AI):** Generates coordinator/driver dispatch summaries and tracks live waste avoided, meals served, and CO2 emissions saved.

## Tech Stack & Tools
- **UI:** Streamlit
- **Optimization:** Google OR-Tools (`pywraplp` + `pywrapcp`)
- **Generative / Agentic AI:** Google GenAI SDK (`gemini-2.5-flash`)
- **Data:** Sample LPU / Phagwara / Jalandhar NGO & Donor dataset (`data.py`)

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

# Surplus Food Redistribution Matching (MoFPI)

Built for **NEXTGEN AI Hackathon 2026** (School of CSE, LPU) under **Theme 03: AI for Social Impact**.

## Problem
Surplus food from kitchens, hostel messes, and events often spoils before reaching NGOs due to short shelf-life, uncoordinated timing, and inefficient pickup routing.

## Solution (Multi-Agent + OR-Tools Architecture)
1. **Agent 1 — Intake & Shelf-Life Agent (Gemini AI):** Extracts structured food items, estimated weight (kg), and shelf-life (hours) from natural English/Hinglish text (with rule-based offline fallback).
2. **Agent 2 — Matching & Route Optimizer (Google OR-Tools):**
   - `pywraplp` (SCIP Linear Solver) matches donors to NGOs under **shelf-life vs travel time**, **quantity vs capacity**, **Haversine distance**, and **time-window** constraints, plus outputs constraint diagnostics for unmatched batches.
   - `pywrapcp` (Routing Solver) computes the shortest pickup/drop sequence.
3. **Agent 3 — Dispatch & Impact Agent (Gemini AI):** Generates coordinator/driver dispatch briefs and tracks live food saved, meals served, and CO2 emissions avoided.

## Tech Stack & Libraries
- **UI & Deployment:** Streamlit, PyDeck (interactive route map), Streamlit Community Cloud
- **Optimization:** Google OR-Tools (`pywraplp`, `pywrapcp`)
- **Generative / Agentic AI:** Google GenAI SDK (`gemini-2.5-flash`)
- **Data:** Python, Pandas, LPU/Phagwara/Jalandhar sample donor & NGO dataset (`data.py`)

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

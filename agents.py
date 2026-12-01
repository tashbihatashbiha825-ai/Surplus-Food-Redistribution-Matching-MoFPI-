"""Gemini AI intake and NGO notification/dispatch agents with smart offline fallback."""

import json
import re
from google import genai


def _estimate_fallback_shelf_life(text_lower: str) -> float:
    """Estimate safe hours based on food keywords when offline."""
    if any(k in text_lower for k in ("milk", "paneer", "raita", "curd", "dairy", "sweet", "kheer")):
        return 2.0
    if any(k in text_lower for k in ("roti", "bread", "dry", "biscuit", "packed", "packaged", "chapati")):
        return 4.5
    return 2.5


def intake_agent_parse(raw_text: str, api_key: str = "") -> dict:
    """Extract structured food details and shelf-life estimate from natural text."""
    if api_key.strip():
        try:
            client = genai.Client(api_key=api_key.strip())
            prompt = f"""
            Extract surplus food details from this text and return ONLY valid JSON:
            Text: "{raw_text}"
            JSON keys required:
            - "food": short description of food (string)
            - "qty_kg": estimated weight in kg as a number (assume 1 plate = 0.4 kg if plates mentioned, 1 roti = 0.05 kg)
            - "shelf_life_hrs": safe remaining hours as a number (e.g. 2.5)
            """
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            match = re.search(r"\{.*\}", resp.text, re.DOTALL)
            if match:
                parsed = json.loads(match.group(0))
                parsed["engine"] = "Gemini 2.5 Flash"
                return parsed
        except Exception:
            pass

    nums = re.findall(r"\d+(?:\.\d+)?", raw_text)
    raw_lower = raw_text.lower()
    if nums:
        val = float(nums[0])
        if "kg" in raw_lower or "kilo" in raw_lower:
            qty = val
        elif any(w in raw_lower for w in ("roti", "chapati", "poori")):
            qty = max(val * 0.05, 1.0)
        else:
            qty = val * 0.4
    else:
        qty = 15.0

    return {
        "food": raw_text[:50].strip() or "Cooked Food",
        "qty_kg": round(qty, 1),
        "shelf_life_hrs": _estimate_fallback_shelf_life(raw_lower),
        "engine": "Fallback Rule Engine",
    }


def build_ngo_alert_message(match: dict, api_key: str = "") -> str:
    """Generate a personalized pickup notification for a specific matched NGO."""
    donor = match["donor"]
    ngo = match["ngo"]
    base_msg = (
        f"URGENT FOOD PICKUP ALERT - {ngo['name']}\n"
        f"Food: {donor['food']} ({match['allocated_kg']} kg | ~{int(match['allocated_kg'] * 2.5)} meals)\n"
        f"Pickup From: {donor['name']}, {donor['address']}\n"
        f"Safe Shelf-Life: {donor['shelf_life_hrs']} hrs | Available till: {donor['available_till_hr']}:00\n"
        f"Distance: {match['distance_km']} km | Est. Travel Time: {match['eta_mins']} mins"
    )
    if api_key.strip():
        try:
            client = genai.Client(api_key=api_key.strip())
            prompt = (
                "Rewrite this surplus food pickup notification for an NGO coordinator in 4 concise, polite lines "
                "keeping all numbers, addresses, and urgency intact:\n" + base_msg
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            if resp.text and resp.text.strip():
                return resp.text.strip()
        except Exception:
            pass
    return base_msg


def dispatch_agent_summary(
    matches: list, unmatched: list, route_km: float, api_key: str = ""
) -> str:
    """Generate an actionable overall dispatch alert for drivers and coordinators."""
    if not matches:
        return "No valid matches found under current shelf-life, distance, or time window constraints."

    if api_key.strip():
        try:
            client = genai.Client(api_key=api_key.strip())
            summary_input = [
                f"{m['donor']['name']} ({m['donor']['address']}) -> {m['ngo']['name']} ({m['allocated_kg']} kg, {m['distance_km']} km, ETA {m['eta_mins']} min)"
                for m in matches
            ]
            unmatched_note = (
                f"Unmatched batches: {len(unmatched)} (due to tight shelf-life/capacity)."
                if unmatched
                else "All surplus food successfully allocated."
            )
            prompt = (
                "Write a crisp, actionable coordinator pickup brief (5 bullet points max) "
                "explaining why these NGOs were selected, route efficiency, and urgent food handling:\n"
                + "\n".join(summary_input)
                + f"\nTotal Optimized Route: {route_km} km\n{unmatched_note}"
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            return resp.text
        except Exception:
            pass

    lines = ["**Auto-Dispatch Brief (Driver & Coordinator):**"]
    for m in matches:
        lines.append(
            f"- **Pickup {m['allocated_kg']} kg** ({m['donor']['food']}) from **{m['donor']['name']}** "
            f"→ **Deliver to {m['ngo']['name']}** ({m['distance_km']} km, ~{m['eta_mins']} mins)"
        )
    lines.append(f"- **Optimized Route Distance:** {route_km} km")
    if unmatched:
        lines.append(
            f"- **Alert:** {len(unmatched)} batch(es) could not be routed safely within shelf-life/capacity limits."
        )
    return "\n".join(lines)

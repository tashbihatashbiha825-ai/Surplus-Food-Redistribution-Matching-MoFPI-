"""Gemini AI intake and dispatch agents with offline fallback."""

import json
import re
from google import genai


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
            - "qty_kg": estimated weight in kg as a number (assume 1 plate = 0.4 kg if plates mentioned)
            - "shelf_life_hrs": safe remaining hours as a number (e.g. 2.5)
            """
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            match = re.search(r"\{.*\}", resp.text, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            pass

    nums = re.findall(r"\d+(?:\.\d+)?", raw_text)
    qty = float(nums[0]) * 0.4 if nums else 15.0
    return {
        "food": raw_text[:45].strip() or "Cooked Food",
        "qty_kg": round(qty, 1),
        "shelf_life_hrs": 2.5,
    }


def dispatch_agent_summary(matches: list, route_km: float, api_key: str = "") -> str:
    """Generate a dispatch alert and matching explanation for drivers and NGOs."""
    if not matches:
        return "No valid matches found under current shelf-life, distance, or time window constraints."

    if api_key.strip():
        try:
            client = genai.Client(api_key=api_key.strip())
            summary_input = [
                f"{m['donor']['name']} -> {m['ngo']['name']} ({m['allocated_kg']} kg, {m['distance_km']} km, ETA {m['eta_mins']} min)"
                for m in matches
            ]
            prompt = (
                "Write a short, actionable pickup dispatch message (4-5 bullet points) "
                "explaining why these NGOs were matched and total route efficiency:\n"
                + "\n".join(summary_input)
                + f"\nTotal Route Distance: {route_km} km"
            )
            resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
            return resp.text
        except Exception:
            pass

    lines = ["**Auto-Dispatch Summary:**"]
    for m in matches:
        lines.append(
            f"- Pickup **{m['allocated_kg']} kg** ({m['donor']['food']}) from **{m['donor']['name']}** "
            f"→ Deliver to **{m['ngo']['name']}** ({m['distance_km']} km, ~{m['eta_mins']} mins)"
        )
    lines.append(f"- **Optimized Route Distance:** {route_km} km")
    return "\n".join(lines)

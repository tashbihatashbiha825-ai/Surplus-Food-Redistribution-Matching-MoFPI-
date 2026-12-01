"""Convert human-readable addresses into GPS coordinates and reverse-geocode live GPS."""

import requests

# Local fallback landmarks for instant resolution if offline or rate-limited
KNOWN_LANDMARKS = {
    "lpu": (31.2554, 75.7049, "Lovely Professional University, Phagwara, Punjab"),
    "lovely professional": (31.2554, 75.7049, "Lovely Professional University, Phagwara, Punjab"),
    "phagwara": (31.2240, 75.7708, "Phagwara, Punjab"),
    "jalandhar cantt": (31.2896, 75.6295, "Jalandhar Cantt, Punjab"),
    "model town jalandhar": (31.3095, 75.5762, "Model Town, Jalandhar, Punjab"),
    "jalandhar": (31.3260, 75.5762, "Jalandhar, Punjab"),
    "rama mandi": (31.3005, 75.6162, "Rama Mandi, Jalandhar, Punjab"),
    "goraya": (31.1250, 75.7710, "Goraya, Punjab"),
    "ludhiana": (30.9010, 75.8573, "Ludhiana, Punjab"),
    "chandigarh": (30.7333, 76.7794, "Chandigarh, India"),
    "amritsar": (31.6340, 74.8723, "Amritsar, Punjab"),
    "delhi": (28.6139, 77.2090, "New Delhi, India"),
}

HEADERS = {"User-Agent": "SurplusFoodRescueAI/1.0 (MoFPI-Hackathon)"}


def geocode_address(address: str) -> tuple[float | None, float | None, str]:
    """
    Resolve a street/city/landmark name to (lat, lon, display_name) via OpenStreetMap Nominatim,
    with fallback to common Punjab landmarks.
    """
    clean = address.strip()
    if not clean:
        return None, None, "Please enter a valid address or landmark."

    queries = [f"{clean}, India", clean] if "india" not in clean.lower() else [clean]

    for query in queries:
        try:
            resp = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": 1},
                headers=HEADERS,
                timeout=5,
            )
            if resp.status_code == 200:
                results = resp.json()
                if results:
                    top = results[0]
                    return (
                        float(top["lat"]),
                        float(top["lon"]),
                        top.get("display_name", clean),
                    )
        except Exception:
            pass

    lower = clean.lower()
    for key, (lat, lon, label) in KNOWN_LANDMARKS.items():
        if key in lower:
            return lat, lon, f"{label} (Offline Landmark Match)"

    return (
        None,
        None,
        "Location not found. Try a clearer city/landmark (e.g., 'Model Town, Jalandhar' or 'Phagwara').",
    )


def reverse_geocode(lat: float, lon: float) -> str:
    """Convert live browser GPS coordinates into a human-readable street/city address."""
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "json"},
            headers=HEADERS,
            timeout=5,
        )
        if resp.status_code == 200:
            data = resp.json()
            if data.get("display_name"):
                return data["display_name"]
    except Exception:
        pass
    return "Current Device Location (GPS Verified)"

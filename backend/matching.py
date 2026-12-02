"""
matching.py - smart NGO matching for MealBridge AI.
Scores each NGO by distance, weighted by how urgent the food is, and
writes a plain-English explanation for every recommendation.
"""
import math
import re
from datetime import datetime


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line distance between two points on Earth, in km."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def parse_quantity(q):
    """'30 meals' -> 30. Falls back to 1 if there is no number."""
    m = re.search(r"\d+", str(q or ""))
    return int(m.group()) if m else 1


def hours_left(expiry):
    if not expiry:
        return None
    try:
        dt = datetime.fromisoformat(expiry)
    except ValueError:
        return None
    return (dt - datetime.now()).total_seconds() / 3600


def urgency_level(expiry):
    h = hours_left(expiry)
    if h is None:
        return "low"
    if h <= 0:
        return "expired"
    if h <= 2:
        return "high"
    if h <= 6:
        return "medium"
    return "low"


def rank_ngos_for_donation(donation, ngos):
    """Return NGOs sorted best-first, each with score, urgency and explanation."""
    urgency = urgency_level(donation.get("expiry_time"))
    h = hours_left(donation.get("expiry_time"))
    # The more urgent the food, the more distance hurts the score.
    weight = {"high": 6, "medium": 4, "low": 3, "expired": 6}[urgency]

    results = []
    for n in ngos:
        if None in (donation.get("lat"), donation.get("lng"), n.get("lat"), n.get("lng")):
            results.append({"ngo_id": n["id"], "name": n["name"], "score": 0,
                            "distance_km": None, "urgency": urgency,
                            "explanation": "Location missing, so distance cannot be calculated."})
            continue
        d = haversine_km(donation["lat"], donation["lng"], n["lat"], n["lng"])
        score = max(0, round(100 - weight * d))
        results.append({"ngo_id": n["id"], "name": n["name"], "score": score,
                        "distance_km": round(d, 1), "urgency": urgency, "explanation": ""})

    results.sort(key=lambda r: r["score"], reverse=True)

    for i, r in enumerate(results):
        if r["distance_km"] is None:
            continue
        parts = [f"{r['distance_km']} km from the pickup point"]
        if i == 0:
            parts.append("best match: closest option")
        if urgency == "high" and h is not None:
            parts.append(f"food expires in {h:.1f} h, so distance is weighted heavily")
        elif urgency == "medium":
            parts.append("food expires within 6 hours")
        elif urgency == "expired":
            parts.append("food may already be past its expiry time")
        r["explanation"] = "; ".join(parts).capitalize() + "."
    return results
"""
router.py  —  Keyword-based query classifier + entity extractor.

Routes:
    'rag'          ICAR PDF knowledge base only
    'weather'      Live weather only
    'mandi'        Mandi prices only
    'weather+rag'  Weather + ICAR crop context → LLM synthesis
    'mandi+rag'    Mandi prices + ICAR crop context → LLM synthesis
"""

import re

# ── Keyword banks ─────────────────────────────────────────────────────────────

WEATHER_KW = {
    "weather", "rain", "rainfall", "temperature", "forecast", "humidity",
    "climate", "monsoon", "drought", "flood", "wind", "mausam", "barish",
    "baarish", "tufan", "aandhi", "garmi", "sardi", "barsaat",
}

MANDI_KW = {
    "price", "mandi", "rate", "market", "cost", "sell", "selling",
    "quintal", "bazaar", "bazar", "bhav", "daam", "krishi mandi",
    "mandibhav", "sabzi", "retail",
}

ADVISORY_KW = {
    "sow", "sowing", "fertiliz", "pest", "disease", "variety", "cultivation",
    "icar", "kharif", "rabi", "crop advisory", "manage", "irrigat", "harvest",
    "spray", "manure", "compost", "seed",
}

CROP_LIST = [
    "rice", "wheat", "maize", "cotton", "sugarcane", "soybean", "mustard",
    "groundnut", "potato", "onion", "tomato", "arhar", "moong", "urad",
    "bajra", "jowar", "sunflower", "turmeric", "ginger", "garlic",
    "chilli", "brinjal", "pea", "mango", "banana", "coconut", "tea",
    "coffee", "rubber", "cardamom", "chickpea", "lentil", "sesame",
    "linseed", "jute", "ragi", "finger millet", "barley", "oat",
    "pomegranate", "grape", "guava", "papaya", "litchi", "cashew",
    "cabbage", "cauliflower", "spinach", "okra", "capsicum", "pear",
    "apple", "sorghum", "pigeon pea", "black gram", "green gram",
]

INDIAN_STATES = [
    "andaman", "andhra pradesh", "arunachal", "assam", "bihar",
    "chhattisgarh", "goa", "gujarat", "haryana", "himachal",
    "jammu", "kashmir", "jharkhand", "karnataka", "kerala",
    "ladakh", "lakshadweep", "madhya pradesh", "maharashtra",
    "manipur", "meghalaya", "mizoram", "nagaland", "odisha",
    "punjab", "rajasthan", "sikkim", "tamil nadu", "telangana",
    "tripura", "uttar pradesh", "uttarakhand", "west bengal",
]

INDIAN_CITIES = [
    "delhi", "mumbai", "kolkata", "chennai", "bangalore", "bengaluru",
    "hyderabad", "pune", "ahmedabad", "jaipur", "lucknow", "patna",
    "bhopal", "chandigarh", "dehradun", "bhubaneswar", "ranchi",
    "guwahati", "nagpur", "surat", "coimbatore", "madurai",
    "visakhapatnam", "amritsar", "ludhiana", "varanasi", "agra",
    "indore", "bhopal", "jabalpur", "jodhpur", "udaipur", "kochi",
    "thiruvananthapuram", "kozhikode", "mysuru", "hubli", "belgaum",
]


def route(query: str) -> str:
    q = query.lower()

    has_weather  = any(kw in q for kw in WEATHER_KW)
    has_mandi    = any(kw in q for kw in MANDI_KW)
    has_crop     = any(crop in q for crop in CROP_LIST)
    has_advisory = any(kw in q for kw in ADVISORY_KW)

    # Combined: weather + crop mentioned → synthesise weather + ICAR advice
    if has_weather and (has_crop or has_advisory):
        return "weather+rag"

    # Combined: mandi + advisory intent → synthesise prices + ICAR cultivation
    if has_mandi and (has_advisory or has_crop):
        return "mandi+rag"

    if has_weather:
        return "weather"
    if has_mandi:
        return "mandi"
    return "rag"


# ── Entity extractors ─────────────────────────────────────────────────────────

def extract_city(query: str) -> str:
    q = query.lower()
    for city in INDIAN_CITIES:
        if city in q:
            return city.title()
    # Preposition heuristic: "weather in <X>", "temperature at <X>"
    m = re.search(r"\b(?:in|for|at|near|of)\s+([A-Za-z]{3,20})", query, re.I)
    if m:
        cand = m.group(1).strip()
        if cand.lower() not in {"the", "my", "our", "this", "that", "which"}:
            return cand.title()
    return "Delhi"


def extract_commodity(query: str) -> str:
    q = query.lower()
    for crop in CROP_LIST:
        if crop in q:
            return crop.title()
    return "Rice"


def extract_state(query: str) -> str | None:
    q = query.lower()
    for state in INDIAN_STATES:
        if state in q:
            # Title-case full official name
            canonical = {
                "andhra pradesh": "Andhra Pradesh",
                "arunachal":      "Arunachal Pradesh",
                "himachal":       "Himachal Pradesh",
                "jammu":          "Jammu & Kashmir",
                "kashmir":        "Jammu & Kashmir",
                "madhya pradesh": "Madhya Pradesh",
                "tamil nadu":     "Tamil Nadu",
                "uttar pradesh":  "Uttar Pradesh",
                "uttarakhand":    "Uttarakhand",
                "west bengal":    "West Bengal",
            }
            return canonical.get(state, state.title())
    return None

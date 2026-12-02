"""
api_clients.py  —  OpenWeatherMap + Agmarknet (data.gov.in) API wrappers.
"""

import os, requests
from dotenv import load_dotenv

load_dotenv()

WEATHER_KEY  = os.getenv("WEATHER_API_KEY", "")
MANDI_KEY    = os.getenv("MANDI_API_KEY",   "")
WEATHER_BASE = "https://api.openweathermap.org/data/2.5"
MANDI_BASE   = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"


# ── Weather ───────────────────────────────────────────────────────────────────

def get_weather(city: str = "Delhi") -> dict:
    """Current weather + 3-day forecast from OpenWeatherMap. Returns structured dict."""
    if not WEATHER_KEY:
        return {"error": "WEATHER_API_KEY not set in .env"}
    try:
        # Current
        r = requests.get(
            f"{WEATHER_BASE}/weather",
            params={"q": city, "appid": WEATHER_KEY, "units": "metric"},
            timeout=8,
        )
        r.raise_for_status()
        d = r.json()

        # 5-day / 3-hour forecast → summarise next 3 days
        rf = requests.get(
            f"{WEATHER_BASE}/forecast",
            params={"q": city, "appid": WEATHER_KEY, "units": "metric", "cnt": 24},
            timeout=8,
        )
        rf.raise_for_status()
        from collections import defaultdict
        daily: dict = defaultdict(list)
        for slot in rf.json().get("list", []):
            daily[slot["dt_txt"][:10]].append(slot["main"]["temp"])
        forecast = [
            {"date": date, "min": round(min(t), 1), "max": round(max(t), 1)}
            for date, t in list(daily.items())[:3]
        ]

        return {
            "city":        d["name"],
            "country":     d.get("sys", {}).get("country", ""),
            "temp":        d["main"]["temp"],
            "feels_like":  d["main"]["feels_like"],
            "humidity":    d["main"]["humidity"],
            "description": d["weather"][0]["description"].capitalize(),
            "wind_speed":  d["wind"]["speed"],
            "visibility":  d.get("visibility", 0) // 1000,
            "clouds":      d.get("clouds", {}).get("all", 0),
            "forecast":    forecast,
        }
    except requests.HTTPError as e:
        return {"error": f"HTTP {e.response.status_code}: city not found or key invalid"}
    except Exception as e:
        return {"error": str(e)}


def format_weather(w: dict) -> str:
    if "error" in w:
        return f"⚠️ Weather unavailable: `{w['error']}`"
    forecast_lines = ""
    if w.get("forecast"):
        forecast_lines = "\n\n**3-Day Forecast:**\n" + "\n".join(
            f"  • {d['date']}: {d['min']}°C – {d['max']}°C" for d in w["forecast"]
        )
    return (
        f"### 🌤️ {w['city']}, {w['country']}\n"
        f"| | |\n|---|---|\n"
        f"| 🌡️ Temp | {w['temp']}°C (feels {w['feels_like']}°C) |\n"
        f"| ☁️ Condition | {w['description']} |\n"
        f"| 💧 Humidity | {w['humidity']}% |\n"
        f"| 🌬️ Wind | {w['wind_speed']} m/s |\n"
        f"| 👁️ Visibility | {w['visibility']} km |\n"
        f"| ☁️ Cloud Cover | {w['clouds']}% |"
        f"{forecast_lines}"
    )


def get_agri_weather_advisory(w: dict, crop: str = "") -> str:
    """Generate agri-specific advice based on weather conditions."""
    if "error" in w:
        return ""
    tips = []
    temp = w.get("temp", 25)
    hum  = w.get("humidity", 50)
    desc = w.get("description", "").lower()
    wind = w.get("wind_speed", 0)

    if hum > 80:
        tips.append("🍄 High humidity — risk of fungal/blight diseases. Consider preventive spray.")
    if temp > 38:
        tips.append("🔥 Extreme heat — increase irrigation frequency; avoid midday field operations.")
    if temp < 10:
        tips.append("❄️ Cold stress — protect seedlings; delay sowing/transplanting.")
    if "rain" in desc or "drizzle" in desc or "storm" in desc:
        tips.append("🌧️ Rain expected — postpone pesticide & fertilizer application to prevent wash-off.")
    if wind > 10:
        tips.append("💨 Strong winds — avoid foliar spray today.")
    if not tips:
        tips.append("✅ Weather conditions are suitable for routine farm operations.")

    crop_tag = f" for **{crop}**" if crop else ""
    return "\n\n**🌾 Agri Weather Advisory" + crop_tag + ":**\n" + "\n".join(tips)


# ── Mandi prices ─────────────────────────────────────────────────────────────

def get_mandi(commodity: str = "Rice", state: str = "", limit: int = 15) -> dict:
    """Fetch mandi prices from Agmarknet (data.gov.in)."""
    if not MANDI_KEY:
        return {"error": "MANDI_API_KEY not set in .env"}
    params = {
        "api-key": MANDI_KEY,
        "format":  "json",
        "limit":   limit,
        "filters[commodity]": commodity,
    }
    if state:
        params["filters[state]"] = state
    try:
        r = requests.get(MANDI_BASE, params=params, timeout=12)
        r.raise_for_status()
        data    = r.json()
        records = data.get("records", [])

        # Price statistics on modal price
        modals = []
        for rec in records:
            try:
                modals.append(float(rec["modal_price"]))
            except (KeyError, ValueError, TypeError):
                pass
        stats = {}
        if modals:
            stats = {
                "avg": round(sum(modals) / len(modals), 2),
                "min": min(modals),
                "max": max(modals),
            }

        return {
            "commodity": commodity,
            "state":     state or "All India",
            "records":   records,
            "total":     data.get("total", 0),
            "stats":     stats,
        }
    except requests.HTTPError as e:
        return {"error": f"HTTP {e.response.status_code}"}
    except Exception as e:
        return {"error": str(e)}


def format_mandi(m: dict) -> str:
    if "error" in m:
        return f"⚠️ Mandi data unavailable: `{m['error']}`"
    if not m["records"]:
        return f"📭 No mandi records found for **{m['commodity']}** in {m['state']}."

    stats = m.get("stats", {})
    stats_md = ""
    if stats:
        stats_md = (
            f"\n\n**Price Summary (₹/quintal — Modal):** "
            f"Avg ₹{stats['avg']} | Min ₹{stats['min']} | Max ₹{stats['max']}"
        )

    header = (
        f"### 🏪 Mandi Prices — {m['commodity']} | {m['state']}\n"
        f"*{len(m['records'])} of {m['total']} records — Agmarknet*"
        f"{stats_md}\n\n"
    )
    table = "| Market | District | State | Min ₹ | Max ₹ | Modal ₹ | Date |\n"
    table += "|--------|----------|-------|-------|-------|---------|------|\n"
    for rec in m["records"]:
        table += (
            f"| {rec.get('market','?')} "
            f"| {rec.get('district','?')} "
            f"| {rec.get('state','?')} "
            f"| {rec.get('min_price','?')} "
            f"| {rec.get('max_price','?')} "
            f"| {rec.get('modal_price','?')} "
            f"| {rec.get('arrival_date','?')} |\n"
        )
    return header + table

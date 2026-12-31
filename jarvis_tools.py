"""Jarvis's tools: weather and trusted-only web search."""
import os
from pathlib import Path
from urllib.parse import urlparse

import requests

TIMEOUT = 12
SOURCES_FILE = Path(__file__).with_name("trusted_sources.txt")

WMO = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "freezing drizzle", 57: "heavy freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain",
    67: "heavy freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light showers", 81: "showers", 82: "violent showers",
    85: "light snow showers", 86: "heavy snow showers", 95: "thunderstorm",
    96: "thunderstorm with hail", 99: "thunderstorm with heavy hail",
}

TOOL_SPECS = [
    {"type": "function", "function": {
        "name": "get_weather",
        "description": "Current weather, next 12 hours and 7-day forecast. Leave place "
                       "empty to use the user's exact current location.",
        "parameters": {"type": "object", "properties": {
            "place": {"type": "string", "description": "City name, only if the user named one"}}},
    }},
    {"type": "function", "function": {
        "name": "search_web",
        "description": "Search the web, limited to the user's trusted sources. Use for news, "
                       "prices, people's current roles, or anything that may have changed.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string"}}, "required": ["query"]},
    }},
]


def trusted_domains():
    lines = SOURCES_FILE.read_text(encoding="utf-8").splitlines()
    return [d for d in (l.split("#")[0].strip().lower() for l in lines) if d]


def is_trusted(url, domains):
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    return parts.scheme in ("http", "https") and any(
        host == d or host.endswith("." + d) for d in domains)


def get_weather(lat=None, lon=None, place=""):
    label = "your current location"
    if place:
        r = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                         params={"name": place, "count": 1}, timeout=TIMEOUT)
        r.raise_for_status()
        hits = r.json().get("results") or []
        if not hits:
            return {"error": f"Could not find a place called {place}."}
        lat, lon = hits[0]["latitude"], hits[0]["longitude"]
        label = ", ".join(x for x in (hits[0]["name"], hits[0].get("admin1"),
                                      hits[0].get("country")) if x)
    if lat is None or lon is None:
        return {"error": "No location was shared. Ask the user to allow location, or name a city."}

    params = {
        "latitude": lat, "longitude": lon, "timezone": "auto",
        "forecast_days": 7, "forecast_hours": 12,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                   "precipitation,weather_code,wind_speed_10m",
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max,sunrise,sunset",
    }
    if os.environ.get("JARVIS_UNITS", "imperial") == "imperial":
        params.update(temperature_unit="fahrenheit", wind_speed_unit="mph",
                      precipitation_unit="inch")
    r = requests.get("https://api.open-meteo.com/v1/forecast", params=params, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()

    def rows(block):
        out = [dict(zip(block, vals)) for vals in zip(*block.values())]
        for row in out:
            row["conditions"] = WMO.get(row.pop("weather_code", None), "unknown")
        return out

    now = dict(data["current"])
    now["conditions"] = WMO.get(now.pop("weather_code", None), "unknown")
    return {"location": label, "units": data.get("current_units"), "now": now,
            "next_12_hours": rows(data["hourly"]), "next_7_days": rows(data["daily"])}


def search_web(query):
    key = os.environ.get("TAVILY_API_KEY")
    if not key:
        return {"error": "Web search is not set up yet: TAVILY_API_KEY is missing."}
    domains = trusted_domains()
    if not domains:
        return {"error": "The trusted source list is empty, so nothing can be searched."}
    r = requests.post("https://api.tavily.com/search",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"query": query, "include_domains": domains, "max_results": 5},
                      timeout=TIMEOUT)
    r.raise_for_status()
    # Checked again here, so an untrusted site can't get in even if the search service slips.
    hits = [{"title": h.get("title", ""), "url": h["url"], "content": h.get("content", "")[:1500]}
            for h in r.json().get("results", []) if is_trusted(h.get("url", ""), domains)]
    return {"results": hits} if hits else {"error": "Nothing found in the trusted sources."}

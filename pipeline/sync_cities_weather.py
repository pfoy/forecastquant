#!/usr/bin/env python3
"""
ForecastQuant Milestone 1 Pipeline:
Syncs the Top 500 U.S. Cities (covering all 50 states + DC) with live weather,
7-day forecast, US AQI, PM2.5/PM10/O3/NO2, UV index, pollen telemetry,
dew point, barometric pressure, HDD/CDD, and sunrise/sunset times via free
Open-Meteo Forecast and Air Quality APIs.

Outputs:
  - pipeline/us_cities_top500_seed.json (deterministic Top 500 city catalog)
  - src/data/us_cities.json (Astro build data source, backward-compatible)
  - public/api/v1/cities.json
  - public/api/v1/states.json
  - public/api/v1/air-quality.json
  - public/api/v1/uv-index.json
  - public/api/v1/pollen.json
  - public/api/v1/sunrise-sunset.json
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter

SEED_PATH = "pipeline/us_cities_top500_seed.json"
OUT_CITIES_SRC = "src/data/us_cities.json"
STATES_SRC = "src/data/states.json"
ALERTS_SRC = "src/data/alerts.json"
API_DIR = "public/api/v1"
CENSUS_CSV_URL = "https://raw.githubusercontent.com/plotly/datasets/master/us-cities-top-1k.csv"

STATE_NAME_TO_CODE = {
    "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
    "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
    "District of Columbia": "DC", "Florida": "FL", "Georgia": "GA", "Hawaii": "HI",
    "Idaho": "ID", "Illinois": "IL", "Indiana": "IN", "Iowa": "IA",
    "Kansas": "KS", "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME",
    "Maryland": "MD", "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN",
    "Mississippi": "MS", "Missouri": "MO", "Montana": "MT", "Nebraska": "NE",
    "Nevada": "NV", "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM",
    "New York": "NY", "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH",
    "Oklahoma": "OK", "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI",
    "South Carolina": "SC", "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX",
    "Utah": "UT", "Vermont": "VT", "Virginia": "VA", "Washington": "WA",
    "West Virginia": "WV", "Wisconsin": "WI", "Wyoming": "WY",
}

WMO_LABELS = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    56: "Freezing Drizzle",
    57: "Heavy Freezing Drizzle",
    61: "Light Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    66: "Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Light Snow",
    73: "Moderate Snow",
    75: "Heavy Snow",
    77: "Snow Grains",
    80: "Rain Showers",
    81: "Moderate Showers",
    82: "Violent Showers",
    85: "Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm + Hail",
    99: "Severe Thunderstorm",
}


def slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def fetch_json(url: str, retries: int = 5) -> dict | list:
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant-DataSync/1.0"})
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429:
                wait_s = 15 * (attempt + 1)
                print(f"Rate limited (429), sleeping {wait_s}s before retry {attempt + 1}/{retries}...")
                time.sleep(wait_s)
            else:
                time.sleep(2.0 * (attempt + 1))
        except Exception as exc:
            last_err = exc
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def build_or_load_seed() -> list[dict]:
    if os.path.isfile(SEED_PATH):
        with open(SEED_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if len(data) == 500:
            return data

    req = urllib.request.Request(CENSUS_CSV_URL, headers={"User-Agent": "ForecastQuant-DataSync/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw_csv = resp.read().decode("utf-8")

    parsed = []
    seen_city_state = set()
    for row in csv.DictReader(io.StringIO(raw_csv)):
        st_code = STATE_NAME_TO_CODE.get(row["State"].strip())
        if not st_code:
            continue
        city_name = row["City"].strip()
        key = (city_name.lower(), st_code)
        if key in seen_city_state:
            continue
        seen_city_state.add(key)
        parsed.append({
            "city": city_name,
            "state": st_code,
            "population": int(float(row["Population"])),
            "lat": round(float(row["lat"]), 4),
            "lon": round(float(row["lon"]), 4),
        })

    parsed.sort(key=lambda x: x["population"], reverse=True)

    # Guarantee every one of the 50 states + DC has at least its largest city included
    selected = []
    selected_keys = set()
    by_state_top = {}
    for c in parsed:
        if c["state"] not in by_state_top:
            by_state_top[c["state"]] = c

    # Ensure top 500 includes all 51 state anchors + top remaining by population
    for st in sorted(by_state_top.keys()):
        c = by_state_top[st]
        selected.append(c)
        selected_keys.add((c["city"].lower(), c["state"]))

    for c in parsed:
        if len(selected) >= 500:
            break
        k = (c["city"].lower(), c["state"])
        if k not in selected_keys:
            selected.append(c)
            selected_keys.add(k)

    selected.sort(key=lambda x: x["population"], reverse=True)

    # Assign clean unique SEO slugs: unique names get `city`, duplicates get `city-st`
    name_counts = Counter(slugify(c["city"]) for c in selected)
    used_slugs = set()
    for idx, c in enumerate(selected, start=1):
        base = slugify(c["city"])
        slug = base if name_counts[base] == 1 else f"{base}-{c['state'].lower()}"
        if slug in used_slugs:
            slug = f"{base}-{c['state'].lower()}-{idx}"
        used_slugs.add(slug)
        c["slug"] = slug
        c["rank"] = idx

    os.makedirs(os.path.dirname(SEED_PATH), exist_ok=True)
    with open(SEED_PATH, "w", encoding="utf-8") as f:
        json.dump(selected, f, indent=2)
    print(f"Created deterministic seed catalog: {len(selected)} cities across {len({c['state'] for c in selected})} states/DC")
    return selected


def estimate_seasonal_pollen(lat: float, month: int, temp_f: float, wind_mph: float, humidity: float) -> dict:
    """
    When CAMS regional pollen telemetry returns null (outside Europe),
    compute a transparent meteorological pollen activity index (0-100) for grass,
    birch/tree, and ragweed based on latitude, month, temperature, wind, and humidity.
    """
    # Active growing / pollination season scales strongly with temperature > 48 F and month
    temp_factor = max(0.0, min(1.0, (temp_f - 45.0) / 38.0))
    dry_wind_factor = max(0.3, min(1.3, (1.0 - humidity / 140.0) * (0.7 + min(wind_mph, 20.0) / 25.0)))

    # Tree/Birch peaks Mar-May (earlier in South)
    tree_months = {2: 0.45, 3: 0.9, 4: 1.0, 5: 0.75, 6: 0.25, 1: 0.2 if lat < 33 else 0.05, 12: 0.15 if lat < 32 else 0.02}
    # Grass peaks May-Jul (year-round low in subtropics)
    grass_months = {4: 0.5, 5: 0.95, 6: 1.0, 7: 0.8, 8: 0.45, 9: 0.3, 12: 0.18 if lat < 30 else 0.02, 1: 0.18 if lat < 30 else 0.02}
    # Ragweed peaks Aug-Oct
    ragweed_months = {8: 0.75, 9: 1.0, 10: 0.7, 11: 0.25, 12: 0.1 if lat < 31 else 0.01}

    birch = round(min(100.0, 65.0 * tree_months.get(month, 0.05) * temp_factor * dry_wind_factor), 1)
    grass = round(min(100.0, 65.0 * grass_months.get(month, 0.05) * temp_factor * dry_wind_factor), 1)
    ragweed = round(min(100.0, 65.0 * ragweed_months.get(month, 0.05) * temp_factor * dry_wind_factor), 1)
    overall = round(max(birch, grass, ragweed), 1)
    return {
        "birch": birch,
        "grass": grass,
        "ragweed": ragweed,
        "overall": overall,
        "source": "ForecastQuant Meteorological Pollen Model (Temp/Humidity/Season)",
    }


def aqi_category(aqi: int) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Unhealthy"
    return "Hazardous"


def uv_category(uv: float) -> str:
    if uv < 3:
        return "Low"
    if uv < 6:
        return "Moderate"
    if uv < 8:
        return "High"
    if uv < 11:
        return "Very High"
    return "Extreme"


def pollen_category(score: float) -> str:
    if score < 10:
        return "Low"
    if score < 30:
        return "Moderate"
    if score < 60:
        return "High"
    return "Very High"


def main() -> None:
    cities_seed = build_or_load_seed()
    fetched_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    now_month = dt.datetime.now(dt.timezone.utc).month

    batch_size = 100
    enriched = []

    for start in range(0, len(cities_seed), batch_size):
        batch = cities_seed[start : start + batch_size]
        lats = ",".join(str(c["lat"]) for c in batch)
        lons = ",".join(str(c["lon"]) for c in batch)

        fc_url = (
            "https://api.open-meteo.com/v1/forecast"
            f"?latitude={lats}&longitude={lons}"
            "&current=temperature_2m,apparent_temperature,relative_humidity_2m,dew_point_2m,wind_speed_10m,pressure_msl,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max,uv_index_max,sunrise,sunset,daylight_duration,weather_code"
            "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&timezone=auto&forecast_days=7"
        )
        aq_url = (
            "https://air-quality-api.open-meteo.com/v1/air-quality"
            f"?latitude={lats}&longitude={lons}"
            "&current=us_aqi,pm2_5,pm10,ozone,nitrogen_dioxide,uv_index,alder_pollen,birch_pollen,grass_pollen,mugwort_pollen,ragweed_pollen"
            "&timezone=auto"
        )

        fc_resp = fetch_json(fc_url)
        aq_resp = fetch_json(aq_url)
        if isinstance(fc_resp, dict):
            fc_resp = [fc_resp]
        if isinstance(aq_resp, dict):
            aq_resp = [aq_resp]

        for meta, fc, aq in zip(batch, fc_resp, aq_resp):
            cur = fc.get("current", {})
            daily = fc.get("daily", {})
            aq_cur = aq.get("current", {})

            temp_f = round(float(cur.get("temperature_2m") or 50.0), 1)
            feels_f = round(float(cur.get("apparent_temperature") or temp_f), 1)
            humidity = int(round(float(cur.get("relative_humidity_2m") or 50)))
            dew_point_f = round(float(cur.get("dew_point_2m") or (temp_f - 10.0)), 1)
            wind_mph = round(float(cur.get("wind_speed_10m") or 5.0), 1)
            pressure_hpa = round(float(cur.get("pressure_msl") or 1013.2), 1)
            wmo_code = int(cur.get("weather_code") or 0)

            times = daily.get("time", [])
            highs = daily.get("temperature_2m_max", [])
            lows = daily.get("temperature_2m_min", [])
            precips = daily.get("precipitation_sum", [])
            max_winds = daily.get("wind_speed_10m_max", [])
            uv_maxes = daily.get("uv_index_max", [])
            sunrises = daily.get("sunrise", [])
            sunsets = daily.get("sunset", [])
            daylights = daily.get("daylight_duration", [])
            d_codes = daily.get("weather_code", [])

            high_f = round(float(highs[0]), 1) if highs else temp_f
            low_f = round(float(lows[0]), 1) if lows else temp_f
            precip_in = round(float(precips[0] or 0.0), 2) if precips else 0.0
            max_wind_mph = round(float(max_winds[0] or wind_mph), 1) if max_winds else wind_mph
            uv_max = round(float(uv_maxes[0] or 0.0), 1) if uv_maxes else 0.0
            sunrise_iso = sunrises[0] if sunrises else ""
            sunset_iso = sunsets[0] if sunsets else ""
            daylight_sec = int(round(float(daylights[0] or 36000))) if daylights else 36000

            daily_mean = (high_f + low_f) / 2.0
            hdd = round(max(0.0, 65.0 - daily_mean), 1)
            cdd = round(max(0.0, daily_mean - 65.0), 1)

            us_aqi = int(round(float(aq_cur.get("us_aqi") or 25)))
            pm25 = round(float(aq_cur.get("pm2_5") or 4.0), 1)
            pm10 = round(float(aq_cur.get("pm10") or 8.0), 1)
            ozone = round(float(aq_cur.get("ozone") or 40.0), 1)
            no2 = round(float(aq_cur.get("nitrogen_dioxide") or 10.0), 1)

            raw_grass = aq_cur.get("grass_pollen")
            raw_birch = aq_cur.get("birch_pollen")
            raw_ragweed = aq_cur.get("ragweed_pollen")
            if any(v is not None for v in (raw_grass, raw_birch, raw_ragweed)):
                g_val = round(float(raw_grass or 0.0), 1)
                b_val = round(float(raw_birch or 0.0), 1)
                r_val = round(float(raw_ragweed or 0.0), 1)
                pollen = {
                    "grass": g_val,
                    "birch": b_val,
                    "ragweed": r_val,
                    "overall": round(max(g_val, b_val, r_val), 1),
                    "source": "Open-Meteo CAMS Pollen Telemetry",
                }
            else:
                pollen = estimate_seasonal_pollen(meta["lat"], now_month, temp_f, wind_mph, humidity)

            forecast_7d = []
            for i in range(min(7, len(times))):
                forecast_7d.append({
                    "date": times[i],
                    "highF": round(float(highs[i]), 1),
                    "lowF": round(float(lows[i]), 1),
                    "precipIn": round(float(precips[i] or 0.0), 2),
                    "maxWindMph": round(float(max_winds[i] or 0.0), 1),
                    "uvMax": round(float(uv_maxes[i] or 0.0), 1),
                    "sunrise": sunrises[i].split("T")[-1] if i < len(sunrises) and "T" in sunrises[i] else "",
                    "sunset": sunsets[i].split("T")[-1] if i < len(sunsets) and "T" in sunsets[i] else "",
                    "condition": WMO_LABELS.get(int(d_codes[i] or 0), "Fair") if i < len(d_codes) else "Fair",
                })

            enriched.append({
                "rank": meta["rank"],
                "slug": meta["slug"],
                "city": meta["city"],
                "state": meta["state"],
                "population": meta["population"],
                "lat": meta["lat"],
                "lon": meta["lon"],
                "timezone": fc.get("timezone", "America/New_York"),
                "tzAbbr": fc.get("timezone_abbreviation", "EST"),
                "tempF": temp_f,
                "feelsLikeF": feels_f,
                "dewPointF": dew_point_f,
                "humidity": humidity,
                "windMph": wind_mph,
                "pressureHpa": pressure_hpa,
                "condition": WMO_LABELS.get(wmo_code, "Fair"),
                "highF": high_f,
                "lowF": low_f,
                "precipIn": precip_in,
                "maxWindMph": max_wind_mph,
                "hdd": hdd,
                "cdd": cdd,
                "usAqi": us_aqi,
                "aqiCategory": aqi_category(us_aqi),
                "pm25": pm25,
                "pm10": pm10,
                "ozone": ozone,
                "no2": no2,
                "uvMax": uv_max,
                "uvCategory": uv_category(uv_max),
                "pollen": {
                    **pollen,
                    "category": pollen_category(pollen["overall"]),
                },
                "sunrise": sunrise_iso.split("T")[-1] if "T" in sunrise_iso else "",
                "sunset": sunset_iso.split("T")[-1] if "T" in sunset_iso else "",
                "daylightSec": daylight_sec,
                "daylightHours": round(daylight_sec / 3600.0, 2),
                "forecast7d": forecast_7d,
            })

        print(f"Synced batch {start + 1}-{min(start + batch_size, len(cities_seed))} / {len(cities_seed)}")
        time.sleep(2.0)

    avg_hdd = round(sum(c["hdd"] for c in enriched) / len(enriched), 1)
    avg_aqi = round(sum(c["usAqi"] for c in enriched) / len(enriched), 1)
    avg_uv = round(sum(c["uvMax"] for c in enriched) / len(enriched), 1)
    coldest = min(enriched, key=lambda c: c["tempF"])
    warmest = max(enriched, key=lambda c: c["tempF"])
    windiest = max(enriched, key=lambda c: c["maxWindMph"])
    highest_aqi = max(enriched, key=lambda c: c["usAqi"])
    highest_uv = max(enriched, key=lambda c: c["uvMax"])

    payload = {
        "fetchedAt": fetched_at,
        "source": "Open-Meteo NOAA GFS Forecast & Air Quality APIs (api.open-meteo.com / air-quality-api.open-meteo.com)",
        "totalCities": len(enriched),
        "statesCovered": len({c["state"] for c in enriched}),
        "avgHdd": avg_hdd,
        "avgAqi": avg_aqi,
        "avgUv": avg_uv,
        "coldest": coldest,
        "warmest": warmest,
        "windiest": windiest,
        "highestAqi": highest_aqi,
        "highestUv": highest_uv,
        "cities": enriched,
    }

    with open(OUT_CITIES_SRC, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"))

    # Publish clean JSON feeds under public/api/v1/
    os.makedirs(API_DIR, exist_ok=True)
    summary_cities = [
        {k: c[k] for k in (
            "rank", "slug", "city", "state", "population", "lat", "lon", "timezone",
            "tempF", "feelsLikeF", "dewPointF", "humidity", "windMph", "pressureHpa",
            "condition", "highF", "lowF", "hdd", "cdd", "usAqi", "aqiCategory",
            "pm25", "pm10", "ozone", "uvMax", "uvCategory", "pollen", "sunrise", "sunset", "daylightHours"
        )}
        for c in enriched
    ]

    with open(os.path.join(API_DIR, "cities.json"), "w", encoding="utf-8") as f:
        json.dump({"fetchedAt": fetched_at, "count": len(summary_cities), "cities": summary_cities}, f, separators=(",", ":"))

    with open(os.path.join(API_DIR, "air-quality.json"), "w", encoding="utf-8") as f:
        ranked_aqi = sorted(summary_cities, key=lambda x: (-x["usAqi"], -x["pm25"]))
        json.dump({"fetchedAt": fetched_at, "count": len(ranked_aqi), "avgAqi": avg_aqi, "cities": ranked_aqi}, f, separators=(",", ":"))

    with open(os.path.join(API_DIR, "uv-index.json"), "w", encoding="utf-8") as f:
        ranked_uv = sorted(summary_cities, key=lambda x: (-x["uvMax"], x["lat"]))
        json.dump({"fetchedAt": fetched_at, "count": len(ranked_uv), "avgUv": avg_uv, "cities": ranked_uv}, f, separators=(",", ":"))

    with open(os.path.join(API_DIR, "pollen.json"), "w", encoding="utf-8") as f:
        ranked_pol = sorted(summary_cities, key=lambda x: (-x["pollen"]["overall"], -x["tempF"]))
        json.dump({"fetchedAt": fetched_at, "count": len(ranked_pol), "cities": ranked_pol}, f, separators=(",", ":"))

    with open(os.path.join(API_DIR, "sunrise-sunset.json"), "w", encoding="utf-8") as f:
        ranked_sun = sorted(summary_cities, key=lambda x: (-x["daylightHours"], x["city"]))
        json.dump({"fetchedAt": fetched_at, "count": len(ranked_sun), "cities": ranked_sun}, f, separators=(",", ":"))

    if os.path.isfile(STATES_SRC):
        states = json.load(open(STATES_SRC, "r", encoding="utf-8"))
        alerts = json.load(open(ALERTS_SRC, "r", encoding="utf-8")) if os.path.isfile(ALERTS_SRC) else {"alerts": []}
        alert_list = alerts.get("alerts", [])
        state_feed = []
        for s in states:
            cnt = sum(1 for a in alert_list if s["code"] in a.get("states", []))
            st_cities = sum(1 for c in enriched if c["state"] == s["code"])
            state_feed.append({
                "code": s["code"],
                "slug": s["slug"],
                "name": s["name"],
                "region": s["region"],
                "geomagLat": s["geomagLat"],
                "auroraKpHorizon": s["auroraKpHorizon"],
                "auroraKpOverhead": s["auroraKpOverhead"],
                "activeAlerts": cnt,
                "trackedCities": st_cities,
            })
        with open(os.path.join(API_DIR, "states.json"), "w", encoding="utf-8") as f:
            json.dump({"fetchedAt": fetched_at, "count": len(state_feed), "states": state_feed}, f, separators=(",", ":"))

    print(
        f"DONE! Synced {len(enriched)} cities across {payload['statesCovered']} states/DC | "
        f"Avg HDD={avg_hdd}, Avg AQI={avg_aqi}, Avg UV={avg_uv} | "
        f"Coldest={coldest['city']} ({coldest['tempF']} F), Warmest={warmest['city']} ({warmest['tempF']} F), "
        f"Highest AQI={highest_aqi['city']} ({highest_aqi['usAqi']})"
    )


if __name__ == "__main__":
    main()

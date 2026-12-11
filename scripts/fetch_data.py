#!/usr/bin/env python3
"""
Fetch live primary-source weather, seismic, space weather, and climate-utility data for ForecastQuant:
1. NOAA / National Weather Service Active Severe Weather Alerts (api.weather.gov)
2. USGS M4.5+ Global Earthquakes Last 7 Days (earthquake.usgs.gov)
3. NOAA Space Weather Prediction Center Planetary Kp Index & G/R/S Scales (services.swpc.noaa.gov)
4. FRED Weather-Sensitive Utility & Heating Benchmarks (fred.stlouisfed.org)
"""
import csv
import io
import json
import os
import urllib.request
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "src", "data")
os.makedirs(DATA_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": "(ForecastQuant/1.0, editorial@forecastquant.com)",
    "Accept": "application/geo+json, application/json",
}


def fetch_json(url, timeout=20):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def fetch_text(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_text(s):
    if not s:
        return ""
    return (
        s.replace("\u2014", " - ")
        .replace("\u2013", "-")
        .replace("\r\n", " ")
        .replace("\n", " ")
        .strip()
    )


def pull_nws_alerts():
    print("Fetching NOAA/NWS active alerts...")
    url = "https://api.weather.gov/alerts/active?status=actual&severity=Extreme,Severe,Moderate"
    raw = fetch_json(url, timeout=25)
    features = raw.get("features", [])
    severity_counts = Counter()
    event_counts = Counter()
    state_counts = Counter()
    alerts = []

    for f in features:
        p = f.get("properties", {})
        sev = p.get("severity") or "Unknown"
        event = clean_text(p.get("event") or "Weather Advisory")
        area = clean_text(p.get("areaDesc") or "United States")
        headline = clean_text(p.get("headline") or f"{event} for {area}")
        sender = clean_text(p.get("senderName") or "National Weather Service")
        certainty = p.get("certainty") or "Observed"
        urgency = p.get("urgency") or "Expected"
        effective = p.get("effective") or p.get("sent") or ""
        expires = p.get("expires") or ""
        alert_id = p.get("id") or f.get("id") or ""
        desc = clean_text(p.get("description") or "")[:340]
        if len(desc) == 340:
            desc = desc.rsplit(" ", 1)[0] + "..."

        # Extract state codes from UGC zones (e.g., AKZ321 -> AK)
        ugcs = (p.get("geocode") or {}).get("UGC") or []
        states = sorted({u[:2] for u in ugcs if len(u) >= 2 and u[:2].isalpha()})
        for st in states:
            state_counts[st] += 1

        severity_counts[sev] += 1
        event_counts[event] += 1

        alerts.append({
            "id": alert_id,
            "event": event,
            "severity": sev,
            "urgency": urgency,
            "certainty": certainty,
            "area": area[:160] + ("..." if len(area) > 160 else ""),
            "states": states[:6],
            "headline": headline[:200],
            "sender": sender,
            "effective": effective,
            "expires": expires,
            "summary": desc,
        })

    sev_rank = {"Extreme": 0, "Severe": 1, "Moderate": 2}
    alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 9), a["effective"]), reverse=False)
    # Within each severity, newest first
    alerts.sort(key=lambda a: (sev_rank.get(a["severity"], 9), "" if not a["effective"] else -int(datetime.fromisoformat(a["effective"].replace("Z", "+00:00")).timestamp())))

    top_events = [{"event": k, "count": v} for k, v in event_counts.most_common(12)]
    top_states = [{"state": k, "count": v} for k, v in state_counts.most_common(15)]

    out = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "NOAA National Weather Service API (api.weather.gov)",
        "totalActive": len(alerts),
        "severityCounts": {
            "Extreme": severity_counts.get("Extreme", 0),
            "Severe": severity_counts.get("Severe", 0),
            "Moderate": severity_counts.get("Moderate", 0),
        },
        "topEvents": top_events,
        "topStates": top_states,
        "alerts": alerts[:120],
    }
    with open(os.path.join(DATA_DIR, "alerts.json"), "w") as fp:
        json.dump(out, fp, indent=2)
    print(f"Saved {len(alerts)} active alerts ({out['severityCounts']})")
    return out


def pull_usgs_earthquakes():
    print("Fetching USGS M4.5+ earthquakes (7 days)...")
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"
    raw = fetch_json(url, timeout=25)
    features = raw.get("features", [])
    quakes = []
    for f in features:
        p = f.get("properties", {})
        g = f.get("geometry", {})
        coords = g.get("coordinates") or [0, 0, 0]
        mag = p.get("mag")
        if mag is None:
            continue
        ts_ms = p.get("time") or 0
        iso_time = datetime.fromtimestamp(ts_ms / 1000.0, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        quakes.append({
            "id": f.get("id") or "",
            "mag": round(float(mag), 1),
            "place": clean_text(p.get("place") or "Global Ocean"),
            "time": iso_time,
            "depthKm": round(float(coords[2]), 1) if len(coords) > 2 and coords[2] is not None else 10.0,
            "lat": round(float(coords[1]), 3) if len(coords) > 1 else 0.0,
            "lon": round(float(coords[0]), 3) if len(coords) > 0 else 0.0,
            "tsunami": int(p.get("tsunami") or 0),
            "alert": p.get("alert") or "none",
            "felt": int(p.get("felt") or 0),
            "url": p.get("url") or "https://earthquake.usgs.gov/",
        })

    quakes.sort(key=lambda q: q["time"], reverse=True)
    max_quake = max(quakes, key=lambda q: q["mag"]) if quakes else None
    m6_plus = sum(1 for q in quakes if q["mag"] >= 6.0)
    m5_plus = sum(1 for q in quakes if q["mag"] >= 5.0)
    tsunami_count = sum(1 for q in quakes if q["tsunami"] > 0)
    avg_depth = round(sum(q["depthKm"] for q in quakes) / len(quakes), 1) if quakes else 0.0

    out = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "USGS Earthquake Hazards Program (M4.5+ 7-Day Feed)",
        "totalCount": len(quakes),
        "m6PlusCount": m6_plus,
        "m5PlusCount": m5_plus,
        "tsunamiFlagged": tsunami_count,
        "avgDepthKm": avg_depth,
        "maxQuake": max_quake,
        "earthquakes": quakes[:100],
    }
    with open(os.path.join(DATA_DIR, "earthquakes.json"), "w") as fp:
        json.dump(out, fp, indent=2)
    print(f"Saved {len(quakes)} M4.5+ quakes (max M{max_quake['mag'] if max_quake else 0}, M6+: {m6_plus})")
    return out


def pull_space_weather():
    print("Fetching NOAA SWPC Kp index & space weather scales...")
    kp_raw = fetch_json("https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json", timeout=20)
    scales_raw = fetch_json("https://services.swpc.noaa.gov/products/noaa-scales.json", timeout=20)

    # kp_raw is list of dicts: [{"time_tag":"2026-12-11T18:00:00","Kp":1.33,"a_running":5,"station_count":8}, ...]
    kp_rows = []
    for row in kp_raw:
        try:
            if isinstance(row, dict):
                t = row.get("time_tag") or ""
                kp_val = float(row.get("Kp"))
                a_idx = int(float(row.get("a_running") or 0))
            elif isinstance(row, list) and len(row) >= 3 and row[0] != "time_tag":
                t = row[0]
                kp_val = float(row[1])
                a_idx = int(float(row[2])) if row[2] not in (None, "") else 0
            else:
                continue
            kp_rows.append({
                "time": t,
                "kp": round(kp_val, 2),
                "aIndex": a_idx,
            })
        except Exception:
            continue

    recent_kp = kp_rows[-24:]
    latest_kp = recent_kp[-1] if recent_kp else {"time": "", "kp": 0.0, "aIndex": 0}
    max_24h_kp = max((r["kp"] for r in recent_kp[-8:]), default=0.0)
    max_72h_kp = max((r["kp"] for r in recent_kp), default=0.0)

    # Current & forecast scales from noaa-scales.json ("0" is current, "1" is today, "2" tomorrow, "3" day 3)
    curr = scales_raw.get("0") or {}
    day1 = scales_raw.get("1") or {}
    day2 = scales_raw.get("2") or {}
    day3 = scales_raw.get("3") or {}

    def fmt_scale(block):
        return {
            "date": block.get("DateStamp") or "",
            "time": block.get("TimeStamp") or "",
            "R": {"scale": str((block.get("R") or {}).get("Scale") or "0"), "text": clean_text((block.get("R") or {}).get("Text") or "none")},
            "S": {"scale": str((block.get("S") or {}).get("Scale") or "0"), "text": clean_text((block.get("S") or {}).get("Text") or "none")},
            "G": {"scale": str((block.get("G") or {}).get("Scale") or "0"), "text": clean_text((block.get("G") or {}).get("Text") or "none")},
        }

    solar_wind_kms = None
    bt_nt = None
    bz_nt = None
    f107_flux = None
    try:
        sw = fetch_json("https://services.swpc.noaa.gov/products/summary/solar-wind-speed.json", timeout=10)
        if isinstance(sw, list) and sw:
            solar_wind_kms = int(float(sw[0].get("proton_speed") or 0))
    except Exception as e:
        print(f"Solar wind speed fallback: {e}")
    try:
        mag = fetch_json("https://services.swpc.noaa.gov/products/summary/solar-wind-mag-field.json", timeout=10)
        if isinstance(mag, list) and mag:
            bt_nt = float(mag[0].get("bt") or 0)
            bz_nt = float(mag[0].get("bz_gsm") or 0)
    except Exception as e:
        print(f"Solar wind mag fallback: {e}")
    try:
        fl = fetch_json("https://services.swpc.noaa.gov/products/summary/10cm-flux.json", timeout=10)
        if isinstance(fl, list) and fl:
            f107_flux = int(float(fl[0].get("flux") or 0))
    except Exception as e:
        print(f"F10.7 flux fallback: {e}")

    # Approximate aurora southern-most horizon latitude from Kp
    def aurora_lat(kp):
        if kp >= 8:
            return 42
        if kp >= 7:
            return 45
        if kp >= 6:
            return 48
        if kp >= 5:
            return 51
        if kp >= 4:
            return 55
        if kp >= 3:
            return 59
        return 64

    out = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "NOAA Space Weather Prediction Center (swpc.noaa.gov)",
        "latestKp": latest_kp["kp"],
        "latestKpTime": latest_kp["time"],
        "max24hKp": round(max_24h_kp, 2),
        "max72hKp": round(max_72h_kp, 2),
        "auroraVisibilityLat": aurora_lat(max_24h_kp),
        "solarWindSpeedKms": solar_wind_kms,
        "btNt": bt_nt,
        "bzNt": bz_nt,
        "f107Flux": f107_flux,
        "currentScales": fmt_scale(curr),
        "forecastDays": [fmt_scale(day1), fmt_scale(day2), fmt_scale(day3)],
        "kpHistory": recent_kp,
    }
    with open(os.path.join(DATA_DIR, "space_weather.json"), "w") as fp:
        json.dump(out, fp, indent=2)
    print(f"Saved SWPC space weather: latest Kp={out['latestKp']}, 24h max Kp={out['max24hKp']}, solar wind={solar_wind_kms} km/s, Bt={bt_nt} nT, Bz={bz_nt} nT, F10.7={f107_flux}")
    return out


def pull_us_cities():
    print("Fetching 20-city US NOAA GFS weather & HDD/CDD telemetry...")
    cities = [
        ("New York", "NY", 40.7128, -74.0060),
        ("Chicago", "IL", 41.8781, -87.6298),
        ("Los Angeles", "CA", 34.0522, -118.2437),
        ("Houston", "TX", 29.7604, -95.3698),
        ("Phoenix", "AZ", 33.4484, -112.0740),
        ("Miami", "FL", 25.7617, -80.1918),
        ("Seattle", "WA", 47.6062, -122.3321),
        ("Denver", "CO", 39.7392, -104.9903),
        ("Boston", "MA", 42.3601, -71.0589),
        ("Minneapolis", "MN", 44.9778, -93.2650),
        ("Dallas", "TX", 32.7767, -96.7970),
        ("Atlanta", "GA", 33.7490, -84.3880),
        ("Washington", "DC", 38.9072, -77.0369),
        ("Detroit", "MI", 42.3314, -83.0458),
        ("San Francisco", "CA", 37.7749, -122.4194),
        ("Salt Lake City", "UT", 40.7608, -111.8910),
        ("Anchorage", "AK", 61.2181, -149.9003),
        ("New Orleans", "LA", 29.9511, -90.0715),
        ("Philadelphia", "PA", 39.9526, -75.1652),
        ("Honolulu", "HI", 21.3069, -157.8583),
    ]
    lats = ",".join(str(c[2]) for c in cities)
    lons = ",".join(str(c[3]) for c in cities)
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,pressure_msl,precipitation"
        "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max"
        "&temperature_unit=fahrenheit&wind_speed_unit=mph&precipitation_unit=inch&forecast_days=3&timezone=auto"
    )
    raw = fetch_json(url, timeout=15)
    rows = []
    for c, item in zip(cities, raw):
        cur = item.get("current", {})
        d = item.get("daily", {})
        tmax = d.get("temperature_2m_max", [None])[0]
        tmin = d.get("temperature_2m_min", [None])[0]
        avg_t = round((tmax + tmin) / 2.0, 1) if tmax is not None and tmin is not None else cur.get("temperature_2m", 50)
        hdd = round(max(0.0, 65.0 - avg_t), 1)
        cdd = round(max(0.0, avg_t - 65.0), 1)
        rows.append({
            "city": c[0],
            "state": c[1],
            "lat": c[2],
            "lon": c[3],
            "tempF": round(cur.get("temperature_2m", 0), 1),
            "feelsLikeF": round(cur.get("apparent_temperature", 0), 1),
            "humidity": int(cur.get("relative_humidity_2m", 0)),
            "windMph": round(cur.get("wind_speed_10m", 0), 1),
            "pressureHpa": round(cur.get("pressure_msl", 1013), 1),
            "highF": round(tmax, 1) if tmax is not None else None,
            "lowF": round(tmin, 1) if tmin is not None else None,
            "precipIn": round((d.get("precipitation_sum") or [0])[0], 2),
            "maxWindMph": round((d.get("wind_speed_10m_max") or [0])[0], 1),
            "hdd": hdd,
            "cdd": cdd,
        })

    out = {
        "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "NOAA GFS / Open-Meteo Meteorological Forecast API",
        "avgHdd": round(sum(r["hdd"] for r in rows) / len(rows), 1),
        "coldest": min(rows, key=lambda r: r["tempF"]),
        "warmest": max(rows, key=lambda r: r["tempF"]),
        "windiest": max(rows, key=lambda r: r["maxWindMph"]),
        "cities": rows,
    }
    with open(os.path.join(DATA_DIR, "us_cities.json"), "w") as fp:
        json.dump(out, fp, indent=2)
    print(f"Saved {len(rows)} US cities (Avg HDD: {out['avgHdd']})")
    return out


if __name__ == "__main__":
    pull_nws_alerts()
    pull_usgs_earthquakes()
    pull_space_weather()
    pull_us_cities()
    print("ALL LIVE DATA FETCHED SUCCESSFULLY.")

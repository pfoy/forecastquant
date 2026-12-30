#!/usr/bin/env python3
"""
ForecastQuant Milestone 4 Pipeline:
Syncs the Top 250 U.S. NOAA CO-OPS Coastal & Great Lakes Tide/Water-Level Stations
enriched with live 48-hour High/Low Tide Predictions (MLLW), live Water Temperatures (F),
and nearest live NDBC Marine Buoy wind, wave height, wave period, and pressure observations.

Sources (100% free, zero-key federal APIs):
  - NOAA CO-OPS Metadata API (api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=waterlevels)
  - NOAA CO-OPS DataGetter API (predictions + water_temperature)
  - NOAA NDBC Latest Observations (ndbc.noaa.gov/data/latest_obs/latest_obs.txt)

Outputs:
  - src/data/tides.json
  - public/api/v1/tides.json
  - public/api/v1/buoys.json
"""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import json
import math
import os
import re
import urllib.request
from collections import Counter

OUT_TIDES_SRC = "src/data/tides.json"
API_DIR = "public/api/v1"

US_STATES_TERR = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI",
    "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN",
    "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH",
    "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA",
    "WV", "WI", "WY", "PR", "VI", "GU", "AS", "MP",
}


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().strip())
    return s.strip("-")


def haversine_mi(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1.0, a)))


def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant-TideSync/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def parse_float(val: str) -> float | None:
    if not val or val in ("MM", "N/A", "999", "999.0", "99.0", "99.00"):
        return None
    try:
        return float(val)
    except ValueError:
        return None


def fetch_ndbc_buoys() -> list[dict]:
    raw = fetch_text("https://www.ndbc.noaa.gov/data/latest_obs/latest_obs.txt", timeout=25)
    buoys = []
    for line in raw.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 19:
            continue
        stn = parts[0]
        lat = parse_float(parts[1])
        lon = parse_float(parts[2])
        if lat is None or lon is None:
            continue
        wspd_ms = parse_float(parts[9])
        gst_ms = parse_float(parts[10])
        wvht_m = parse_float(parts[11])
        dpd_s = parse_float(parts[12])
        pres_hpa = parse_float(parts[15])
        atmp_c = parse_float(parts[17])
        wtmp_c = parse_float(parts[18])

        buoys.append({
            "stationId": stn,
            "lat": round(lat, 4),
            "lon": round(lon, 4),
            "obsTimeUtc": f"{parts[3]}-{parts[4]}-{parts[5]}T{parts[6]}:{parts[7]}Z",
            "windKt": round(wspd_ms * 1.94384, 1) if wspd_ms is not None else None,
            "windMph": round(wspd_ms * 2.23694, 1) if wspd_ms is not None else None,
            "gustMph": round(gst_ms * 2.23694, 1) if gst_ms is not None else None,
            "waveHeightFt": round(wvht_m * 3.28084, 1) if wvht_m is not None else None,
            "wavePeriodSec": round(dpd_s, 1) if dpd_s is not None else None,
            "pressureHpa": round(pres_hpa, 1) if pres_hpa is not None else None,
            "airTempF": round(atmp_c * 9 / 5 + 32, 1) if atmp_c is not None else None,
            "waterTempF": round(wtmp_c * 9 / 5 + 32, 1) if wtmp_c is not None else None,
        })
    print(f"Loaded {len(buoys)} live NDBC marine buoy observations")
    return buoys


def nearest_buoy(lat: float, lon: float, buoys: list[dict], max_mi: float = 120.0) -> tuple[dict | None, float | None]:
    best = None
    best_d = max_mi
    for b in buoys:
        # Fast bounding-box prefilter (~2 deg)
        if abs(b["lat"] - lat) > 2.2 or abs(b["lon"] - lon) > 2.8:
            continue
        if b["waterTempF"] is None and b["waveHeightFt"] is None and b["windMph"] is None:
            continue
        d = haversine_mi(lat, lon, b["lat"], b["lon"])
        if d < best_d:
            best_d = d
            best = b
    return best, (round(best_d, 1) if best else None)


def fetch_station_details(st: dict, begin_date: str, buoys: list[dict]) -> dict:
    sid = st["id"]
    is_tidal = bool(st.get("tidal", True)) and not bool(st.get("greatlakes", False))

    predictions = []
    if is_tidal:
        pred_url = (
            f"https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
            f"?station={sid}&product=predictions&datum=MLLW&begin_date={begin_date}"
            f"&range=48&time_zone=lst_ldt&units=english&interval=hilo&format=json"
        )
        try:
            pd = json.loads(fetch_text(pred_url, timeout=12))
            for p in pd.get("predictions", [])[:10]:
                predictions.append({
                    "time": p.get("t", ""),
                    "heightFt": round(float(p["v"]), 2),
                    "type": "High" if p.get("type") == "H" else "Low",
                })
        except Exception:
            pass

    water_temp_f = None
    wt_url = (
        f"https://api.tidesandcurrents.noaa.gov/api/prod/datagetter"
        f"?station={sid}&product=water_temperature&date=latest&time_zone=lst_ldt&units=english&format=json"
    )
    try:
        wd = json.loads(fetch_text(wt_url, timeout=10))
        rows = wd.get("data", [])
        if rows and rows[-1].get("v"):
            water_temp_f = round(float(rows[-1]["v"]), 1)
    except Exception:
        pass

    nb, nb_mi = nearest_buoy(st["lat"], st["lon"], buoys)
    if water_temp_f is None and nb and nb["waterTempF"] is not None:
        water_temp_f = nb["waterTempF"]

    highs = [p["heightFt"] for p in predictions if p["type"] == "High"]
    lows = [p["heightFt"] for p in predictions if p["type"] == "Low"]
    max_high = max(highs) if highs else None
    min_low = min(lows) if lows else None
    tide_range = round(max_high - min_low, 2) if (max_high is not None and min_low is not None) else None

    return {
        "stationId": sid,
        "slug": st["slug"],
        "name": st["name"],
        "state": st["state"],
        "lat": round(st["lat"], 4),
        "lon": round(st["lon"], 4),
        "regionType": "Great Lakes" if st.get("greatlakes") else "Coastal Tidal",
        "waterTempF": water_temp_f,
        "airTempF": nb["airTempF"] if nb else None,
        "windMph": nb["windMph"] if nb else None,
        "windKt": nb["windKt"] if nb else None,
        "gustMph": nb["gustMph"] if nb else None,
        "waveHeightFt": nb["waveHeightFt"] if nb else None,
        "wavePeriodSec": nb["wavePeriodSec"] if nb else None,
        "pressureHpa": nb["pressureHpa"] if nb else None,
        "nearestBuoyId": nb["stationId"] if nb else None,
        "nearestBuoyDistMi": nb_mi,
        "nextHigh": next((p for p in predictions if p["type"] == "High"), None),
        "nextLow": next((p for p in predictions if p["type"] == "Low"), None),
        "maxTideFt": max_high,
        "minTideFt": min_low,
        "tideRangeFt": tide_range,
        "predictions": predictions,
    }


def main() -> None:
    fetched_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    begin_date = dt.date.today().strftime("%Y%m%d")

    buoys = fetch_ndbc_buoys()

    meta_raw = json.loads(
        fetch_text("https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=waterlevels", timeout=25)
    )
    raw_stations = meta_raw.get("stations", [])

    candidates = []
    for s in raw_stations:
        st_code = (s.get("state") or "").strip().upper()
        if st_code not in US_STATES_TERR:
            continue
        lat = s.get("lat")
        lon = s.get("lng")
        if lat is None or lon is None:
            continue
        candidates.append({
            "id": str(s["id"]),
            "name": s["name"].strip(),
            "state": st_code,
            "lat": float(lat),
            "lon": float(lon),
            "tidal": bool(s.get("tidal", True)),
            "greatlakes": bool(s.get("greatlakes", False)),
        })

    # Prioritize coastal tidal stations + Great Lakes stations across all coastal states, cap at Top 250
    candidates.sort(key=lambda x: (0 if x["state"] not in ("PR", "VI", "GU", "AS", "MP") else 1, 0 if x["tidal"] else 1, x["state"], x["name"]))
    selected = candidates[:250]

    # Assign unique SEO slugs
    base_counts = Counter(slugify(f"{c['name']}-{c['state']}") for c in selected)
    used_slugs = set()
    for c in selected:
        base = slugify(f"{c['name']}-{c['state']}")
        slug = base if (base_counts[base] == 1 and base not in used_slugs) else f"{base}-{c['id']}"
        used_slugs.add(slug)
        c["slug"] = slug

    enriched = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
        futs = [ex.submit(fetch_station_details, c, begin_date, buoys) for c in selected]
        for fut in concurrent.futures.as_completed(futs):
            enriched.append(fut.result())

    enriched.sort(key=lambda x: (x["state"], x["name"]))
    for idx, st in enumerate(enriched, start=1):
        st["rank"] = idx

    with_wt = [s for s in enriched if s["waterTempF"] is not None]
    with_pred = [s for s in enriched if s["predictions"]]
    with_wave = [s for s in enriched if s["waveHeightFt"] is not None]
    warmest_water = max(with_wt, key=lambda s: s["waterTempF"]) if with_wt else None
    coldest_water = min(with_wt, key=lambda s: s["waterTempF"]) if with_wt else None
    biggest_range = max([s for s in enriched if s["tideRangeFt"] is not None], key=lambda s: s["tideRangeFt"], default=None)

    tides_payload = {
        "fetchedAt": fetched_at,
        "source": "NOAA CO-OPS Tides & Currents API & NOAA NDBC Marine Buoy Network",
        "totalStations": len(enriched),
        "statesCovered": len({s["state"] for s in enriched}),
        "stationsWithTidePredictions": len(with_pred),
        "stationsWithWaterTemp": len(with_wt),
        "stationsWithWaveData": len(with_wave),
        "warmestWater": {"name": warmest_water["name"], "state": warmest_water["state"], "slug": warmest_water["slug"], "waterTempF": warmest_water["waterTempF"]} if warmest_water else None,
        "coldestWater": {"name": coldest_water["name"], "state": coldest_water["state"], "slug": coldest_water["slug"], "waterTempF": coldest_water["waterTempF"]} if coldest_water else None,
        "largestTideRange": {"name": biggest_range["name"], "state": biggest_range["state"], "slug": biggest_range["slug"], "tideRangeFt": biggest_range["tideRangeFt"]} if biggest_range else None,
        "stations": enriched,
    }

    os.makedirs(API_DIR, exist_ok=True)
    with open(OUT_TIDES_SRC, "w", encoding="utf-8") as f:
        json.dump(tides_payload, f, separators=(",", ":"))
    with open(os.path.join(API_DIR, "tides.json"), "w", encoding="utf-8") as f:
        json.dump(tides_payload, f, separators=(",", ":"))
    with open(os.path.join(API_DIR, "buoys.json"), "w", encoding="utf-8") as f:
        json.dump({"fetchedAt": fetched_at, "count": len(buoys), "buoys": buoys}, f, separators=(",", ":"))

    print(
        f"MILESTONE 4 SYNC COMPLETE | {len(enriched)} NOAA CO-OPS stations across {tides_payload['statesCovered']} states/territories | "
        f"Tide predictions: {len(with_pred)} | Live Water Temp: {len(with_wt)} | Live Wave Height: {len(with_wave)} | "
        f"NDBC Buoys published: {len(buoys)}"
    )


if __name__ == "__main__":
    main()

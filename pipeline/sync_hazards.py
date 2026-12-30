#!/usr/bin/env python3
"""
ForecastQuant Milestone 3 Pipeline:
Syncs three live federal severe-hazard feeds:
  1. NOAA National Hurricane Center (nhc.noaa.gov/CurrentStorms.json)
     + official 2026 & 2027 WMO/NHC Atlantic & Eastern Pacific storm lists
     + NOAA 1991-2020 climatological basin benchmarks
  2. NIFC Active Wildfires (WFIGS_Incident_Locations_Current ArcGIS FeatureServer)
     + active incident list, total acres burned, % containment, state breakdown
  3. NOAA Storm Prediction Center (spc.noaa.gov/climo/reports/)
     + 14-day rolling tornado, hail, and damaging wind storm reports
     + active NWS Tornado & Severe Thunderstorm Watches/Warnings (api.weather.gov)

Outputs:
  - src/data/hurricanes.json & public/api/v1/hurricanes.json
  - src/data/wildfires.json  & public/api/v1/wildfires.json
  - src/data/tornadoes.json  & public/api/v1/tornadoes.json
"""

from __future__ import annotations

import concurrent.futures
import csv
import datetime as dt
import io
import json
import os
import urllib.parse
import urllib.request
from collections import Counter

API_DIR = "public/api/v1"

ATLANTIC_NAMES_2026 = [
    "Arthur", "Bertha", "Cristobal", "Dolly", "Edouard", "Fay", "Gonzalo",
    "Hanna", "Isaias", "Josephine", "Kyle", "Leah", "Marco", "Nana",
    "Omar", "Paulette", "Rene", "Sally", "Teddy", "Vicky", "Wilfred",
]
ATLANTIC_NAMES_2027 = [
    "Ana", "Bill", "Claudette", "Danny", "Elsa", "Fred", "Grace",
    "Henri", "Imani", "Julian", "Kate", "Larry", "Mindy", "Nicholas",
    "Odette", "Peter", "Rose", "Sam", "Teresa", "Victor", "Wanda",
]
EPAC_NAMES_2026 = [
    "Amanda", "Boris", "Cristina", "Douglas", "Elida", "Fausto", "Genevieve",
    "Hernan", "Iselle", "Julio", "Karina", "Lowell", "Marie", "Norbert",
    "Odalys", "Polo", "Rachel", "Simon", "Trudy", "Vance", "Winnie",
    "Xavier", "Yolanda", "Zeke",
]
EPAC_NAMES_2027 = [
    "Andres", "Blanca", "Carlos", "Dolores", "Enrique", "Felicia", "Guillermo",
    "Hilda", "Ignacio", "Jimena", "Kevin", "Linda", "Marty", "Nora",
    "Olaf", "Pamela", "Rick", "Sandra", "Terry", "Vivian", "Waldo",
    "Xina", "York", "Zelda",
]

HISTORICAL_ATLANTIC_SEASONS = [
    {"year": "1991-2020 NOAA Normal", "named": 14, "hurricanes": 7, "major": 3, "ace": 122.5, "notes": "Official NOAA NHC 30-year Atlantic baseline."},
    {"year": "2024", "named": 18, "hurricanes": 11, "major": 5, "ace": 161.6, "notes": "Hyperactive season featuring Cat 5 Beryl, Cat 4 Helene, and Cat 5 Milton."},
    {"year": "2023", "named": 20, "hurricanes": 7, "major": 3, "ace": 145.6, "notes": "Fourth-most named storms on record despite strong El Nino."},
    {"year": "2022", "named": 14, "hurricanes": 8, "major": 2, "ace": 95.1, "notes": "Cat 4 Hurricane Ian caused historic Southwest Florida storm surge."},
    {"year": "2021", "named": 21, "hurricanes": 7, "major": 4, "ace": 145.6, "notes": "Exhausted primary Atlantic name list; Cat 4 Ida struck Louisiana."},
    {"year": "2020", "named": 30, "hurricanes": 14, "major": 7, "ace": 180.4, "notes": "All-time record 30 named storms in a single Atlantic season."},
]


def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant-HazardSync/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def sync_hurricanes(fetched_at: str) -> dict:
    active_storms = []
    try:
        raw = json.loads(fetch_text("https://www.nhc.noaa.gov/CurrentStorms.json", timeout=20))
        for st in raw.get("activeStorms", []):
            active_storms.append({
                "id": st.get("id", ""),
                "binNumber": st.get("binNumber", ""),
                "name": st.get("name", "Unnamed System"),
                "classification": st.get("classification", ""),
                "intensityKt": st.get("intensity", ""),
                "pressureMb": st.get("pressure", ""),
                "lat": st.get("latitudeNumeric"),
                "lon": st.get("longitudeNumeric"),
                "movementDir": st.get("movementDir"),
                "movementSpeedKt": st.get("movementSpeed"),
                "lastUpdate": st.get("lastUpdate", ""),
                "publicAdvisoryUrl": (st.get("publicAdvisory") or {}).get("url", ""),
                "coneUrl": (st.get("trackCone") or {}).get("kmzFile", ""),
            })
    except Exception as exc:
        print(f"NHC fetch warning: {exc}")

    return {
        "fetchedAt": fetched_at,
        "source": "NOAA National Hurricane Center (nhc.noaa.gov/CurrentStorms.json)",
        "activeCount": len(active_storms),
        "activeStorms": active_storms,
        "seasonWindow": {
            "atlantic": "June 1 - November 30 (Peak: September 10)",
            "easternPacific": "May 15 - November 30 (Peak: Late August)",
        },
        "stormNames": {
            "atlantic2026": ATLANTIC_NAMES_2026,
            "atlantic2027": ATLANTIC_NAMES_2027,
            "epac2026": EPAC_NAMES_2026,
            "epac2027": EPAC_NAMES_2027,
        },
        "historicalSeasons": HISTORICAL_ATLANTIC_SEASONS,
    }


def sync_wildfires(fetched_at: str) -> dict:
    base = (
        "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/"
        "WFIGS_Incident_Locations_Current/FeatureServer/0/query"
    )
    params = urllib.parse.urlencode({
        "where": "IncidentTypeCategory='WF'",
        "outFields": "IncidentName,POOState,POOCounty,IncidentSize,DiscoveryAcres,PercentContained,FireDiscoveryDateTime,FireCause,InitialLatitude,InitialLongitude",
        "orderByFields": "IncidentSize DESC",
        "resultRecordCount": 250,
        "f": "json",
    })
    raw = json.loads(fetch_text(f"{base}?{params}", timeout=30))
    feats = raw.get("features", [])

    incidents = []
    state_counter = Counter()
    state_acres = Counter()
    total_acres = 0.0

    for f in feats:
        a = f.get("attributes") or {}
        name = (a.get("IncidentName") or "Unnamed Wildfire").strip()
        raw_st = (a.get("POOState") or "US-NA").strip()
        st_code = raw_st.replace("US-", "") if raw_st.startswith("US-") else raw_st
        county = (a.get("POOCounty") or "Unknown").strip()
        size = a.get("IncidentSize")
        if size is None:
            size = a.get("DiscoveryAcres")
        acres = round(float(size), 1) if size is not None else 0.0
        pct = a.get("PercentContained")
        pct_val = int(round(float(pct))) if pct is not None else None
        disc_ms = a.get("FireDiscoveryDateTime")
        disc_date = (
            dt.datetime.fromtimestamp(disc_ms / 1000.0, tz=dt.timezone.utc).strftime("%Y-%m-%d")
            if disc_ms
            else ""
        )
        cause = (a.get("FireCause") or "Undetermined").strip()
        lat = round(float(a["InitialLatitude"]), 4) if a.get("InitialLatitude") is not None else None
        lon = round(float(a["InitialLongitude"]), 4) if a.get("InitialLongitude") is not None else None

        total_acres += acres
        state_counter[st_code] += 1
        state_acres[st_code] += acres

        incidents.append({
            "name": name,
            "state": st_code,
            "county": county,
            "acres": acres,
            "percentContained": pct_val,
            "discoveryDate": disc_date,
            "cause": cause,
            "lat": lat,
            "lon": lon,
        })

    incidents.sort(key=lambda x: (-x["acres"], x["name"]))
    state_breakdown = [
        {
            "state": st,
            "incidents": cnt,
            "acres": round(state_acres[st], 1),
        }
        for st, cnt in state_counter.most_common()
        if st and st != "NA"
    ]
    large_fires = sum(1 for i in incidents if i["acres"] >= 100)

    return {
        "fetchedAt": fetched_at,
        "source": "National Interagency Fire Center (NIFC WFIGS Active Wildfire Incidents ArcGIS API)",
        "activeCount": len(incidents),
        "largeIncidentCount": large_fires,
        "totalAcres": round(total_acres, 1),
        "statesAffected": len(state_breakdown),
        "stateBreakdown": state_breakdown,
        "incidents": incidents,
    }


def sync_tornadoes(fetched_at: str) -> dict:
    today = dt.date.today()
    days = [today - dt.timedelta(days=i) for i in range(1, 15)]

    def fetch_day_kind(args: tuple[dt.date, str]) -> list[dict]:
        d, kind = args
        yymmdd = d.strftime("%y%m%d")
        url = f"https://www.spc.noaa.gov/climo/reports/{yymmdd}_rpts_filtered_{kind}.csv"
        try:
            text = fetch_text(url, timeout=15)
        except Exception:
            return []
        out = []
        for row in csv.DictReader(io.StringIO(text)):
            st = (row.get("State") or "").strip()
            if not st:
                continue
            metric = (row.get("F_Scale") or row.get("Speed") or row.get("Size") or "").strip()
            out.append({
                "date": d.isoformat(),
                "timeUtc": (row.get("Time") or "").strip(),
                "type": kind,
                "metric": metric,
                "location": (row.get("Location") or "").strip(),
                "county": (row.get("County") or "").strip(),
                "state": st,
                "lat": (row.get("Lat") or "").strip(),
                "lon": (row.get("Lon") or "").strip(),
                "comments": (row.get("Comments") or "").strip()[:220],
            })
        return out

    tasks = [(d, k) for d in days for k in ("torn", "hail", "wind")]
    reports = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for batch in ex.map(fetch_day_kind, tasks):
            reports.extend(batch)

    reports.sort(key=lambda r: (r["date"], r["timeUtc"]), reverse=True)
    torn_count = sum(1 for r in reports if r["type"] == "torn")
    hail_count = sum(1 for r in reports if r["type"] == "hail")
    wind_count = sum(1 for r in reports if r["type"] == "wind")

    state_counts = Counter(r["state"] for r in reports)
    top_states = [{"state": st, "reports": cnt} for st, cnt in state_counts.most_common(15)]

    # Active SPC Tornado / Severe Thunderstorm Watches & Warnings from NOAA NWS CAP
    active_watches = []
    try:
        cap_url = "https://api.weather.gov/alerts/active?event=Tornado%20Watch,Tornado%20Warning,Severe%20Thunderstorm%20Watch,Severe%20Thunderstorm%20Warning"
        cap = json.loads(fetch_text(cap_url, timeout=20))
        for feat in cap.get("features", []):
            p = feat.get("properties") or {}
            active_watches.append({
                "event": p.get("event", ""),
                "severity": p.get("severity", ""),
                "area": p.get("areaDesc", ""),
                "headline": p.get("headline", ""),
                "expires": p.get("expires", ""),
                "sender": p.get("senderName", ""),
            })
    except Exception as exc:
        print(f"NWS severe watch fetch warning: {exc}")

    return {
        "fetchedAt": fetched_at,
        "source": "NOAA Storm Prediction Center (spc.noaa.gov) & NOAA NWS CAP API",
        "windowDays": 14,
        "totalReports": len(reports),
        "tornadoCount": torn_count,
        "hailCount": hail_count,
        "windCount": wind_count,
        "activeWatchCount": len(active_watches),
        "activeWatches": active_watches,
        "topStates": top_states,
        "reports": reports[:250],
    }


def main() -> None:
    fetched_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    os.makedirs(API_DIR, exist_ok=True)

    hurricanes = sync_hurricanes(fetched_at)
    wildfires = sync_wildfires(fetched_at)
    tornadoes = sync_tornadoes(fetched_at)

    for fname, payload in [
        ("hurricanes.json", hurricanes),
        ("wildfires.json", wildfires),
        ("tornadoes.json", tornadoes),
    ]:
        with open(os.path.join("src/data", fname), "w", encoding="utf-8") as f:
            json.dump(payload, f, separators=(",", ":"))
        with open(os.path.join(API_DIR, fname), "w", encoding="utf-8") as f:
            json.dump(payload, f, separators=(",", ":"))

    print(
        f"MILESTONE 3 SYNC COMPLETE | "
        f"NHC Active Storms={hurricanes['activeCount']} | "
        f"NIFC Active Wildfires={wildfires['activeCount']} ({wildfires['totalAcres']:,.1f} acres across {wildfires['statesAffected']} states) | "
        f"SPC 14d Reports={tornadoes['totalReports']} (Tornado={tornadoes['tornadoCount']}, Hail={tornadoes['hailCount']}, Wind={tornadoes['windCount']}, Active Watches={tornadoes['activeWatchCount']})"
    )


if __name__ == "__main__":
    main()

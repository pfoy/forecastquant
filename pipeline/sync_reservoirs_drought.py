#!/usr/bin/env python3
"""
ForecastQuant Milestone 2 Pipeline:
1. Syncs the Top 100 U.S. Reservoirs & Major Lakes with live daily water elevation (ft),
   storage (acre-feet), % of capacity, and historical comparisons from free federal/state APIs:
   - California CDEC JSONDataServlet (cdec.water.ca.gov)
   - USGS NWIS Instantaneous Values (waterservices.usgs.gov/nwis/iv/)
   - USGS NWIS Daily Values for 1-year-ago historical comparison (waterservices.usgs.gov/nwis/dv/)
2. Syncs the official weekly U.S. Drought Monitor (usdmdataservices.unl.edu/api/):
   - National CONUS & All-US D0-D4 percentages (4-week trend)
   - All 50 States + DC D0-D4 percentages
   - Top 150 Most Drought-Impacted U.S. Counties

Outputs:
  - src/data/reservoirs.json
  - src/data/drought_monitor.json
  - public/api/v1/reservoirs.json
  - public/api/v1/drought-monitor.json
"""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import json
import os
import re
import time
import urllib.request

OUT_RESERVOIRS_SRC = "src/data/reservoirs.json"
OUT_DROUGHT_SRC = "src/data/drought_monitor.json"
API_DIR = "public/api/v1"

# 16 Major California CDEC Reservoirs (official DWR capacities in acre-feet & full-pool elevations in ft)
CDEC_RESERVOIRS = [
    {"id": "SHA", "slug": "lake-shasta", "name": "Lake Shasta", "state": "CA", "river": "Sacramento River", "dam": "Shasta Dam", "capacityAf": 4552000, "fullPoolFt": 1067.0, "lat": 40.7185, "lon": -122.4191},
    {"id": "ORO", "slug": "lake-oroville", "name": "Lake Oroville", "state": "CA", "river": "Feather River", "dam": "Oroville Dam", "capacityAf": 3537577, "fullPoolFt": 900.0, "lat": 39.5380, "lon": -121.4831},
    {"id": "CLE", "slug": "trinity-lake", "name": "Trinity Lake", "state": "CA", "river": "Trinity River", "dam": "Trinity Dam", "capacityAf": 2447650, "fullPoolFt": 2370.0, "lat": 40.8012, "lon": -122.7623},
    {"id": "NML", "slug": "new-melones-lake", "name": "New Melones Lake", "state": "CA", "river": "Stanislaus River", "dam": "New Melones Dam", "capacityAf": 2400000, "fullPoolFt": 1088.0, "lat": 37.9491, "lon": -120.5256},
    {"id": "SNL", "slug": "san-luis-reservoir", "name": "San Luis Reservoir", "state": "CA", "river": "Offstream (CVP/SWP)", "dam": "B.F. Sisk Dam", "capacityAf": 2041000, "fullPoolFt": 544.0, "lat": 37.0566, "lon": -121.0738},
    {"id": "DNP", "slug": "don-pedro-reservoir", "name": "Don Pedro Reservoir", "state": "CA", "river": "Tuolumne River", "dam": "New Don Pedro Dam", "capacityAf": 2030000, "fullPoolFt": 830.0, "lat": 37.7016, "lon": -120.4214},
    {"id": "BER", "slug": "lake-berryessa", "name": "Lake Berryessa", "state": "CA", "river": "Putah Creek", "dam": "Monticello Dam", "capacityAf": 1602000, "fullPoolFt": 440.0, "lat": 38.5132, "lon": -122.1041},
    {"id": "EXC", "slug": "lake-mcclure", "name": "Lake McClure", "state": "CA", "river": "Merced River", "dam": "New Exchequer Dam", "capacityAf": 1024600, "fullPoolFt": 867.0, "lat": 37.5858, "lon": -120.2702},
    {"id": "PNF", "slug": "pine-flat-lake", "name": "Pine Flat Lake", "state": "CA", "river": "Kings River", "dam": "Pine Flat Dam", "capacityAf": 1000000, "fullPoolFt": 951.5, "lat": 36.8327, "lon": -119.3251},
    {"id": "FOL", "slug": "folsom-lake", "name": "Folsom Lake", "state": "CA", "river": "American River", "dam": "Folsom Dam", "capacityAf": 977000, "fullPoolFt": 466.0, "lat": 38.7077, "lon": -121.1563},
    {"id": "BUL", "slug": "new-bullards-bar-reservoir", "name": "New Bullards Bar Reservoir", "state": "CA", "river": "North Yuba River", "dam": "New Bullards Bar Dam", "capacityAf": 966103, "fullPoolFt": 1956.0, "lat": 39.3932, "lon": -121.1424},
    {"id": "DVL", "slug": "diamond-valley-lake", "name": "Diamond Valley Lake", "state": "CA", "river": "Offstream (MWD)", "dam": "Domenigoni Dams", "capacityAf": 810000, "fullPoolFt": 1756.0, "lat": 33.6869, "lon": -117.0419},
    {"id": "ISB", "slug": "isabella-lake", "name": "Isabella Lake", "state": "CA", "river": "Kern River", "dam": "Isabella Dam", "capacityAf": 568000, "fullPoolFt": 2605.5, "lat": 35.6463, "lon": -118.4742},
    {"id": "MIL", "slug": "millerton-lake", "name": "Millerton Lake", "state": "CA", "river": "San Joaquin River", "dam": "Friant Dam", "capacityAf": 520500, "fullPoolFt": 578.0, "lat": 37.0019, "lon": -119.7051},
    {"id": "CAS", "slug": "lake-casitas", "name": "Lake Casitas", "state": "CA", "river": "Coyote Creek", "dam": "Casitas Dam", "capacityAf": 237761, "fullPoolFt": 567.0, "lat": 34.3711, "lon": -119.3359},
    {"id": "CCH", "slug": "lake-cachuma", "name": "Lake Cachuma", "state": "CA", "river": "Santa Ynez River", "dam": "Bradbury Dam", "capacityAf": 193305, "fullPoolFt": 753.0, "lat": 34.5830, "lon": -119.9803},
]

# Official USBR HydroData JSON Reservoirs (usbr.gov/uc/water/hydrodata/reservoir_data/{id}/json/{49=elev,17=storage}.json)
USBR_RESERVOIRS = [
    {"id": "921", "slug": "lake-mead", "name": "Lake Mead", "state": "NV", "river": "Colorado River", "dam": "Hoover Dam", "capacityAf": 26120000, "fullPoolFt": 1219.6, "lat": 36.0161, "lon": -114.7377},
    {"id": "919", "slug": "lake-powell", "name": "Lake Powell", "state": "UT", "river": "Colorado River", "dam": "Glen Canyon Dam", "capacityAf": 24322000, "fullPoolFt": 3700.0, "lat": 36.9375, "lon": -111.4843},
]

# Iconic Federal USGS/USBR/USACE Reservoirs (canonical slugs + official capacity/full-pool benchmarks)
USGS_FLAGSHIP = [
    {"site": "10010000", "slug": "great-salt-lake", "name": "Great Salt Lake", "state": "UT", "river": "Bear / Weber / Jordan Basin", "dam": "Natural Terminal Lake", "capacityAf": None, "fullPoolFt": 4200.0},
    {"site": "08154500", "slug": "lake-travis", "name": "Lake Travis", "state": "TX", "river": "Colorado River (TX)", "dam": "Mansfield Dam", "capacityAf": 1134956, "fullPoolFt": 681.0},
    {"site": "02334400", "slug": "lake-lanier", "name": "Lake Lanier", "state": "GA", "river": "Chattahoochee River", "dam": "Buford Dam", "capacityAf": 1917000, "fullPoolFt": 1071.0},
    {"site": "09234400", "slug": "flaming-gorge-reservoir", "name": "Flaming Gorge Reservoir", "state": "UT", "river": "Green River", "dam": "Flaming Gorge Dam", "capacityAf": 3788900, "fullPoolFt": 6040.0},
    {"site": "09422500", "slug": "lake-mohave", "name": "Lake Mohave", "state": "NV", "river": "Colorado River", "dam": "Davis Dam", "capacityAf": 1818300, "fullPoolFt": 647.0},
    {"site": "09427500", "slug": "lake-havasu", "name": "Lake Havasu", "state": "AZ", "river": "Colorado River", "dam": "Parker Dam", "capacityAf": 648000, "fullPoolFt": 450.0},
    {"site": "09355100", "slug": "navajo-reservoir", "name": "Navajo Reservoir", "state": "NM", "river": "San Juan River", "dam": "Navajo Dam", "capacityAf": 1708600, "fullPoolFt": 6085.0},
    {"site": "08360500", "slug": "elephant-butte-reservoir", "name": "Elephant Butte Reservoir", "state": "NM", "river": "Rio Grande", "dam": "Elephant Butte Dam", "capacityAf": 2065010, "fullPoolFt": 4407.0},
    {"site": "09124600", "slug": "blue-mesa-reservoir", "name": "Blue Mesa Reservoir", "state": "CO", "river": "Gunnison River", "dam": "Blue Mesa Dam", "capacityAf": 940700, "fullPoolFt": 7519.4},
    {"site": "12435500", "slug": "fdr-lake-grand-coulee", "name": "Franklin D. Roosevelt Lake", "state": "WA", "river": "Columbia River", "dam": "Grand Coulee Dam", "capacityAf": 9562000, "fullPoolFt": 1290.0},
    {"site": "08039300", "slug": "sam-rayburn-reservoir", "name": "Sam Rayburn Reservoir", "state": "TX", "river": "Angelina River", "dam": "Sam Rayburn Dam", "capacityAf": 2876300, "fullPoolFt": 164.4},
    {"site": "08025350", "slug": "toledo-bend-reservoir", "name": "Toledo Bend Reservoir", "state": "TX", "river": "Sabine River", "dam": "Toledo Bend Dam", "capacityAf": 4477000, "fullPoolFt": 172.0},
    {"site": "07331500", "slug": "lake-texoma", "name": "Lake Texoma", "state": "TX", "river": "Red River", "dam": "Denison Dam", "capacityAf": 2525568, "fullPoolFt": 617.0},
    {"site": "02276400", "slug": "lake-okeechobee", "name": "Lake Okeechobee", "state": "FL", "river": "Kissimmee / Everglades Basin", "dam": "Herbert Hoover Dike", "capacityAf": None, "fullPoolFt": 15.5},
    {"site": "02187250", "slug": "lake-hartwell", "name": "Lake Hartwell", "state": "SC", "river": "Savannah River", "dam": "Hartwell Dam", "capacityAf": 2549600, "fullPoolFt": 660.0},
    {"site": "02142660", "slug": "lake-norman", "name": "Lake Norman", "state": "NC", "river": "Catawba River", "dam": "Cowans Ford Dam", "capacityAf": 1093600, "fullPoolFt": 760.0},
    {"site": "04294500", "slug": "lake-champlain", "name": "Lake Champlain", "state": "VT", "river": "Richelieu / St. Lawrence Basin", "dam": "Natural Glacial Lake", "capacityAf": None, "fullPoolFt": 95.5},
    {"site": "06925500", "slug": "lake-of-the-ozarks", "name": "Lake of the Ozarks", "state": "MO", "river": "Osage River", "dam": "Bagnell Dam", "capacityAf": 1927000, "fullPoolFt": 660.0},
]

# US State FIPS codes for official USDM StateStatistics queries (50 states + DC)
STATE_FIPS = {
    "01": ("AL", "Alabama"), "02": ("AK", "Alaska"), "04": ("AZ", "Arizona"), "05": ("AR", "Arkansas"),
    "06": ("CA", "California"), "08": ("CO", "Colorado"), "09": ("CT", "Connecticut"), "10": ("DE", "Delaware"),
    "11": ("DC", "District of Columbia"), "12": ("FL", "Florida"), "13": ("GA", "Georgia"), "15": ("HI", "Hawaii"),
    "16": ("ID", "Idaho"), "17": ("IL", "Illinois"), "18": ("IN", "Indiana"), "19": ("IA", "Iowa"),
    "20": ("KS", "Kansas"), "21": ("KY", "Kentucky"), "22": ("LA", "Louisiana"), "23": ("ME", "Maine"),
    "24": ("MD", "Maryland"), "25": ("MA", "Massachusetts"), "26": ("MI", "Michigan"), "27": ("MN", "Minnesota"),
    "28": ("MS", "Mississippi"), "29": ("MO", "Missouri"), "30": ("MT", "Montana"), "31": ("NE", "Nebraska"),
    "32": ("NV", "Nevada"), "33": ("NH", "New Hampshire"), "34": ("NJ", "New Jersey"), "35": ("NM", "New Mexico"),
    "36": ("NY", "New York"), "37": ("NC", "North Carolina"), "38": ("ND", "North Dakota"), "39": ("OH", "Ohio"),
    "40": ("OK", "Oklahoma"), "41": ("OR", "Oregon"), "42": ("PA", "Pennsylvania"), "44": ("RI", "Rhode Island"),
    "45": ("SC", "South Carolina"), "46": ("SD", "South Dakota"), "47": ("TN", "Tennessee"), "48": ("TX", "Texas"),
    "49": ("UT", "Utah"), "50": ("VT", "Vermont"), "51": ("VA", "Virginia"), "53": ("WA", "Washington"),
    "54": ("WV", "West Virginia"), "55": ("WI", "Wisconsin"), "56": ("WY", "Wyoming"),
}

DISCOVERY_STATES = ["TX", "CO", "UT", "AZ", "NM", "WA", "OR", "ID", "MT", "WY", "OK", "MO", "GA", "NC", "SC", "NY", "FL", "ND", "SD", "KS"]


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower().strip())
    return s.strip("-")


def clean_usgs_name(raw: str) -> str:
    # Convert "LAKE TRAVIS NR AUSTIN, TX" -> "Lake Travis near Austin"
    s = re.sub(r",\s*[A-Z]{2}$", "", raw.strip())
    s = re.sub(r"\bNR\b", "near", s, flags=re.I)
    s = re.sub(r"\bAT\b", "at", s, flags=re.I)
    s = re.sub(r"\bBLW\b", "below", s, flags=re.I)
    s = re.sub(r"\bABV\b", "above", s, flags=re.I)
    s = re.sub(r"\bRES\b", "Reservoir", s, flags=re.I)
    s = re.sub(r"\bLK\b", "Lake", s, flags=re.I)
    words = s.split()
    minor = {"at", "near", "below", "above", "of", "the", "on", "in"}
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        out.append(lw if (i > 0 and lw in minor) else lw.capitalize())
    return " ".join(out)


def fetch_json(url: str, retries: int = 3, timeout: int = 25):
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant-WaterSync/1.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            last_err = exc
            time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def fetch_usbr_reservoirs(today: dt.date) -> list[dict]:
    import subprocess
    out = []
    target_yoy = (today - dt.timedelta(days=365)).isoformat()
    def get_usbr(url: str):
        for attempt in range(3):
            try:
                raw = subprocess.check_output(["curl", "-sSL", "--max-time", "25", url], text=True)
                if raw.strip().startswith("{"):
                    return json.loads(raw)
            except Exception:
                pass
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(f"USBR fetch failed for {url}")
    for meta in USBR_RESERVOIRS:
        rid = meta["id"]
        elev_json = get_usbr(f"https://www.usbr.gov/uc/water/hydrodata/reservoir_data/{rid}/json/49.json")
        stor_json = get_usbr(f"https://www.usbr.gov/uc/water/hydrodata/reservoir_data/{rid}/json/17.json")
        elev_pts = [p for p in elev_json.get("data", []) if p[1] is not None]
        stor_pts = [p for p in stor_json.get("data", []) if p[1] is not None]
        latest_el = elev_pts[-1] if elev_pts else (today.isoformat(), None)
        latest_st = stor_pts[-1] if stor_pts else (today.isoformat(), None)

        yoy_el = next((p[1] for p in reversed(elev_pts) if p[0] <= target_yoy), None)
        yoy_st = next((p[1] for p in reversed(stor_pts) if p[0] <= target_yoy), None)

        elev_ft = round(float(latest_el[1]), 2) if latest_el[1] is not None else None
        storage_af = int(round(float(latest_st[1]))) if latest_st[1] is not None else None
        pct_cap = round((storage_af / meta["capacityAf"]) * 100.0, 1) if (storage_af is not None and meta["capacityAf"]) else None
        yoy_st_int = int(round(float(yoy_st))) if yoy_st is not None else None
        out.append({
            "slug": meta["slug"],
            "name": meta["name"],
            "state": meta["state"],
            "river": meta["river"],
            "dam": meta["dam"],
            "sourceAgency": "U.S. Bureau of Reclamation (USBR)",
            "stationId": f"USBR-{rid}",
            "lat": meta["lat"],
            "lon": meta["lon"],
            "elevationFt": elev_ft,
            "fullPoolFt": meta["fullPoolFt"],
            "storageAf": storage_af,
            "capacityAf": meta["capacityAf"],
            "percentCapacity": pct_cap,
            "yoyStorageAf": yoy_st_int,
            "yoyDeltaAf": (storage_af - yoy_st_int) if (storage_af is not None and yoy_st_int is not None) else None,
            "yoyDeltaFt": round(elev_ft - float(yoy_el), 2) if (elev_ft is not None and yoy_el is not None) else None,
            "observedDate": latest_el[0],
        })
    print(f"Synced {len(out)} USBR flagship reservoirs (Lake Mead & Lake Powell)")
    return out


def fetch_cdec_reservoirs(today: dt.date) -> list[dict]:
    station_ids = ",".join(r["id"] for r in CDEC_RESERVOIRS)
    start = (today - dt.timedelta(days=10)).isoformat()
    end = today.isoformat()
    url = f"https://cdec.water.ca.gov/dynamicapp/req/JSONDataServlet?Stations={station_ids}&SensorNums=15,6&dur_code=D&Start={start}&End={end}"
    rows = fetch_json(url, timeout=35)

    # Also fetch 1 year ago for YoY comparison
    y_start = (today - dt.timedelta(days=372)).isoformat()
    y_end = (today - dt.timedelta(days=362)).isoformat()
    y_url = f"https://cdec.water.ca.gov/dynamicapp/req/JSONDataServlet?Stations={station_ids}&SensorNums=15,6&dur_code=D&Start={y_start}&End={y_end}"
    try:
        y_rows = fetch_json(y_url, timeout=35)
    except Exception:
        y_rows = []

    latest_map: dict[tuple[str, int], tuple[str, float]] = {}
    for r in rows:
        val = r.get("value")
        if val is None or float(val) < 0:
            continue
        key = (r["stationId"], int(r["SENSOR_NUM"]))
        d = r.get("date", "")
        if key not in latest_map or d >= latest_map[key][0]:
            latest_map[key] = (d, float(val))

    yoy_map: dict[tuple[str, int], tuple[str, float]] = {}
    for r in y_rows:
        val = r.get("value")
        if val is None or float(val) < 0:
            continue
        key = (r["stationId"], int(r["SENSOR_NUM"]))
        d = r.get("date", "")
        if key not in yoy_map or d >= yoy_map[key][0]:
            yoy_map[key] = (d, float(val))

    out = []
    for meta in CDEC_RESERVOIRS:
        sid = meta["id"]
        st_rec = latest_map.get((sid, 15))
        el_rec = latest_map.get((sid, 6))
        y_st_rec = yoy_map.get((sid, 15))
        y_el_rec = yoy_map.get((sid, 6))

        storage_af = int(round(st_rec[1])) if st_rec else None
        elev_ft = round(el_rec[1], 2) if el_rec else None
        obs_date = (st_rec[0] if st_rec else (el_rec[0] if el_rec else today.isoformat()))[:10]

        pct_cap = round((storage_af / meta["capacityAf"]) * 100.0, 1) if (storage_af is not None and meta["capacityAf"]) else None
        yoy_storage_af = int(round(y_st_rec[1])) if y_st_rec else None
        yoy_delta_af = (storage_af - yoy_storage_af) if (storage_af is not None and yoy_storage_af is not None) else None
        yoy_elev_ft = round(y_el_rec[1], 2) if y_el_rec else None
        yoy_delta_ft = round(elev_ft - yoy_elev_ft, 2) if (elev_ft is not None and yoy_elev_ft is not None) else None

        out.append({
            "slug": meta["slug"],
            "name": meta["name"],
            "state": meta["state"],
            "river": meta["river"],
            "dam": meta["dam"],
            "sourceAgency": "California DWR CDEC",
            "stationId": sid,
            "lat": meta["lat"],
            "lon": meta["lon"],
            "elevationFt": elev_ft,
            "fullPoolFt": meta["fullPoolFt"],
            "storageAf": storage_af,
            "capacityAf": meta["capacityAf"],
            "percentCapacity": pct_cap,
            "yoyStorageAf": yoy_storage_af,
            "yoyDeltaAf": yoy_delta_af,
            "yoyDeltaFt": yoy_delta_ft,
            "observedDate": obs_date,
        })
    print(f"Synced {len(out)} California CDEC reservoirs")
    return out


def parse_usgs_timeseries(ts_list: list[dict]) -> dict[str, dict]:
    sites: dict[str, dict] = {}
    for ts in ts_list:
        info = ts.get("sourceInfo", {})
        code = info.get("siteCode", [{}])[0].get("value")
        if not code:
            continue
        pcode = ts.get("variable", {}).get("variableCode", [{}])[0].get("value")
        vals = ts.get("values", [{}])[0].get("value", [])
        valid_val = None
        valid_dt = None
        for v in reversed(vals):
            try:
                fv = float(v["value"])
                if fv > -99999:
                    valid_val = fv
                    valid_dt = v.get("dateTime", "")[:10]
                    break
            except Exception:
                continue
        if valid_val is None:
            continue

        loc = info.get("geoLocation", {}).get("geogLocation", {})
        state_prop = ""
        for prop in info.get("siteProperty", []):
            if prop.get("name") == "stateCd":
                state_prop = STATE_FIPS.get(prop.get("value", ""), ("", ""))[0]

        rec = sites.setdefault(code, {
            "site": code,
            "rawName": info.get("siteName", code),
            "state": state_prop,
            "lat": round(float(loc.get("latitude", 0.0)), 4),
            "lon": round(float(loc.get("longitude", 0.0)), 4),
            "storageAf": None,
            "elevationFt": None,
            "observedDate": valid_dt,
        })
        if valid_dt and (not rec["observedDate"] or valid_dt > rec["observedDate"]):
            rec["observedDate"] = valid_dt
        if pcode == "00054":
            rec["storageAf"] = int(round(valid_val))
        elif pcode in ("62614", "62615", "00062", "00065"):
            if rec["elevationFt"] is None or pcode in ("62614", "62615", "00062"):
                rec["elevationFt"] = round(valid_val, 2)
    return sites


def fetch_usgs_reservoirs(today: dt.date, existing_slugs: set[str], target_total: int = 100) -> list[dict]:
    # 1. Fetch all flagship USGS sites first
    flagship_ids = ",".join(f["site"] for f in USGS_FLAGSHIP)
    iv_url = f"https://waterservices.usgs.gov/nwis/iv/?format=json&sites={flagship_ids}&parameterCd=00054,62614,62615,00062,00065&siteStatus=active"
    flag_data = fetch_json(iv_url, timeout=35)
    flag_parsed = parse_usgs_timeseries(flag_data.get("value", {}).get("timeSeries", []))

    # Also fetch 1-year-ago daily values for flagship sites
    y_start = (today - dt.timedelta(days=372)).isoformat()
    y_end = (today - dt.timedelta(days=360)).isoformat()
    dv_url = f"https://waterservices.usgs.gov/nwis/dv/?format=json&sites={flagship_ids}&parameterCd=00054,62614,62615,00062,00065&startDT={y_start}&endDT={y_end}"
    try:
        y_data = fetch_json(dv_url, timeout=35)
        flag_yoy = parse_usgs_timeseries(y_data.get("value", {}).get("timeSeries", []))
    except Exception:
        flag_yoy = {}

    results = []
    used_sites = set()

    for meta in USGS_FLAGSHIP:
        sid = meta["site"]
        rec = flag_parsed.get(sid)
        if not rec or (rec["elevationFt"] is None and rec["storageAf"] is None):
            continue
        yrec = flag_yoy.get(sid, {})
        storage_af = rec["storageAf"]
        elev_ft = rec["elevationFt"]
        cap = meta["capacityAf"]
        pct_cap = round((storage_af / cap) * 100.0, 1) if (storage_af is not None and cap) else None
        if pct_cap is not None and pct_cap > 125.0:
            pct_cap = None  # Guard against unit mismatch on specific gages

        y_st = yrec.get("storageAf")
        y_el = yrec.get("elevationFt")
        results.append({
            "slug": meta["slug"],
            "name": meta["name"],
            "state": meta["state"],
            "river": meta["river"],
            "dam": meta["dam"],
            "sourceAgency": "USGS Water Services / USBR",
            "stationId": sid,
            "lat": rec["lat"],
            "lon": rec["lon"],
            "elevationFt": elev_ft,
            "fullPoolFt": meta["fullPoolFt"],
            "storageAf": storage_af,
            "capacityAf": cap,
            "percentCapacity": pct_cap,
            "yoyStorageAf": y_st,
            "yoyDeltaAf": (storage_af - y_st) if (storage_af is not None and y_st is not None) else None,
            "yoyDeltaFt": round(elev_ft - y_el, 2) if (elev_ft is not None and y_el is not None) else None,
            "observedDate": rec["observedDate"] or today.isoformat(),
        })
        used_sites.add(sid)
        existing_slugs.add(meta["slug"])

    print(f"Synced {len(results)} flagship USGS/USBR reservoirs")

    # 2. Discover additional active USGS reservoirs (siteType=LK) across major water states
    discovered = []

    def fetch_state_lk(st: str) -> list[dict]:
        u = f"https://waterservices.usgs.gov/nwis/iv/?format=json&stateCd={st}&siteType=LK&parameterCd=00054,62614,62615,00062&siteStatus=active"
        try:
            d = fetch_json(u, retries=2, timeout=25)
            parsed = parse_usgs_timeseries(d.get("value", {}).get("timeSeries", []))
            return list(parsed.values())
        except Exception:
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for batch in ex.map(fetch_state_lk, DISCOVERY_STATES):
            discovered.extend(batch)

    # Sort discovered sites: prioritize those with live storageAf (largest first), then elevationFt
    discovered.sort(key=lambda r: (1 if r["storageAf"] else 0, r["storageAf"] or 0, r["elevationFt"] or 0), reverse=True)

    needed = target_total - len(existing_slugs)
    added = 0
    for rec in discovered:
        if added >= needed:
            break
        if rec["site"] in used_sites:
            continue
        if rec["storageAf"] is None and rec["elevationFt"] is None:
            continue
        # Skip tiny retention ponds if storage is reported and < 2000 AF
        if rec["storageAf"] is not None and rec["storageAf"] < 2000:
            continue
        clean_name = clean_usgs_name(rec["rawName"])
        base_slug = slugify(clean_name)
        if not base_slug or len(base_slug) < 4:
            continue
        slug = base_slug if base_slug not in existing_slugs else f"{base_slug}-{rec['state'].lower()}"
        if slug in existing_slugs:
            continue
        existing_slugs.add(slug)
        used_sites.add(rec["site"])
        results.append({
            "slug": slug,
            "name": clean_name,
            "state": rec["state"] or "US",
            "river": "USGS Monitored Basin",
            "dam": "USGS Gauge " + rec["site"],
            "sourceAgency": "USGS Water Services (NWIS)",
            "stationId": rec["site"],
            "lat": rec["lat"],
            "lon": rec["lon"],
            "elevationFt": rec["elevationFt"],
            "fullPoolFt": None,
            "storageAf": rec["storageAf"],
            "capacityAf": None,
            "percentCapacity": None,
            "yoyStorageAf": None,
            "yoyDeltaAf": None,
            "yoyDeltaFt": None,
            "observedDate": rec["observedDate"] or today.isoformat(),
        })
        added += 1

    print(f"Discovered {added} additional active USGS reservoirs (total USGS={len(results)})")
    return results


def fetch_drought_monitor(today: dt.date) -> dict:
    start_4w = (today - dt.timedelta(days=35)).strftime("%m/%d/%Y")
    start_2w = (today - dt.timedelta(days=14)).strftime("%m/%d/%Y")
    end_str = today.strftime("%m/%d/%Y")

    # 1. National CONUS & All-US trend
    us_url = f"https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=us&startdate={start_4w}&enddate={end_str}&statisticsType=1"
    us_rows = fetch_json(us_url, timeout=25)
    conus_rows = [r for r in us_rows if r.get("areaOfInterest") == "CONUS"]
    all_us_rows = [r for r in us_rows if r.get("areaOfInterest") != "CONUS"]
    conus_rows.sort(key=lambda r: r.get("mapDate", ""), reverse=True)
    all_us_rows.sort(key=lambda r: r.get("mapDate", ""), reverse=True)
    latest_conus = conus_rows[0] if conus_rows else (us_rows[0] if us_rows else {})
    latest_date = (latest_conus.get("mapDate") or today.isoformat())[:10]

    # 2. All 50 States + DC
    def fetch_state_usdm(item: tuple[str, tuple[str, str]]) -> dict | None:
        fips, (code, name) = item
        u = f"https://usdmdataservices.unl.edu/api/StateStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi={fips}&startdate={start_2w}&enddate={end_str}&statisticsType=1"
        try:
            rows = fetch_json(u, retries=2, timeout=20)
            if not rows:
                return None
            rows.sort(key=lambda r: r.get("mapDate", ""), reverse=True)
            r = rows[0]
            return {
                "fips": fips,
                "code": code,
                "name": name,
                "mapDate": r.get("mapDate", "")[:10],
                "none": round(float(r.get("none", 0.0)), 2),
                "d0": round(float(r.get("d0", 0.0)), 2),
                "d1": round(float(r.get("d1", 0.0)), 2),
                "d2": round(float(r.get("d2", 0.0)), 2),
                "d3": round(float(r.get("d3", 0.0)), 2),
                "d4": round(float(r.get("d4", 0.0)), 2),
            }
        except Exception:
            return None

    states_drought = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for res in ex.map(fetch_state_usdm, STATE_FIPS.items()):
            if res:
                states_drought.append(res)

    states_drought.sort(key=lambda s: (s["d4"], s["d3"], s["d2"], s["d1"], s["d0"]), reverse=True)

    # 3. County-level statistics for top 18 drought-impacted states -> Top 150 counties
    top_drought_states = [s["code"] for s in states_drought[:18]]

    def fetch_counties_for_state(st_code: str) -> list[dict]:
        u = f"https://usdmdataservices.unl.edu/api/CountyStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi={st_code}&startdate={start_2w}&enddate={end_str}&statisticsType=1"
        try:
            rows = fetch_json(u, retries=2, timeout=25)
            latest_by_fips: dict[str, dict] = {}
            for r in rows:
                f = r.get("fips")
                d = r.get("mapDate", "")
                if f not in latest_by_fips or d > latest_by_fips[f].get("mapDate", ""):
                    latest_by_fips[f] = r
            out_c = []
            for r in latest_by_fips.values():
                d1 = round(float(r.get("d1", 0.0)), 2)
                if d1 <= 0:
                    continue
                out_c.append({
                    "fips": r.get("fips", ""),
                    "county": r.get("county", ""),
                    "state": r.get("state", st_code),
                    "mapDate": r.get("mapDate", "")[:10],
                    "none": round(float(r.get("none", 0.0)), 2),
                    "d0": round(float(r.get("d0", 0.0)), 2),
                    "d1": d1,
                    "d2": round(float(r.get("d2", 0.0)), 2),
                    "d3": round(float(r.get("d3", 0.0)), 2),
                    "d4": round(float(r.get("d4", 0.0)), 2),
                })
            return out_c
        except Exception:
            return []

    counties = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for batch in ex.map(fetch_counties_for_state, top_drought_states):
            counties.extend(batch)

    counties.sort(key=lambda c: (c["d4"], c["d3"], c["d2"], c["d1"], c["d0"]), reverse=True)
    top_counties = counties[:150]

    print(
        f"Synced USDM ({latest_date}): CONUS D0={latest_conus.get('d0')}%, D1={latest_conus.get('d1')}%, "
        f"D3={latest_conus.get('d3')}%, D4={latest_conus.get('d4')}% | "
        f"{len(states_drought)} states/DC | {len(top_counties)} top drought counties"
    )
    return {
        "fetchedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "U.S. Drought Monitor (NDMC / USDA / NOAA - usdmdataservices.unl.edu)",
        "mapDate": latest_date,
        "conus": {
            "none": round(float(latest_conus.get("none", 0.0)), 2),
            "d0": round(float(latest_conus.get("d0", 0.0)), 2),
            "d1": round(float(latest_conus.get("d1", 0.0)), 2),
            "d2": round(float(latest_conus.get("d2", 0.0)), 2),
            "d3": round(float(latest_conus.get("d3", 0.0)), 2),
            "d4": round(float(latest_conus.get("d4", 0.0)), 2),
        },
        "conusTrend": [
            {
                "mapDate": r.get("mapDate", "")[:10],
                "d0": round(float(r.get("d0", 0.0)), 2),
                "d1": round(float(r.get("d1", 0.0)), 2),
                "d2": round(float(r.get("d2", 0.0)), 2),
                "d3": round(float(r.get("d3", 0.0)), 2),
                "d4": round(float(r.get("d4", 0.0)), 2),
            }
            for r in conus_rows[:5]
        ],
        "statesCount": len(states_drought),
        "states": states_drought,
        "topCountiesCount": len(top_counties),
        "topCounties": top_counties,
    }


def main() -> None:
    today = dt.date.today()
    fetched_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    usbr_list = fetch_usbr_reservoirs(today)
    cdec_list = fetch_cdec_reservoirs(today)
    existing_slugs = {r["slug"] for r in usbr_list + cdec_list}
    usgs_list = fetch_usgs_reservoirs(today, existing_slugs, target_total=100)

    all_reservoirs = usbr_list + cdec_list + usgs_list
    # Sort so iconic major-capacity reservoirs appear at the top
    all_reservoirs.sort(
        key=lambda r: (
            1 if r["capacityAf"] else 0,
            r["capacityAf"] or r["storageAf"] or 0,
            r["elevationFt"] or 0,
        ),
        reverse=True,
    )
    all_reservoirs = all_reservoirs[:100]
    for i, r in enumerate(all_reservoirs, start=1):
        r["rank"] = i

    with_cap = [r for r in all_reservoirs if r["percentCapacity"] is not None]
    avg_pct = round(sum(r["percentCapacity"] for r in with_cap) / len(with_cap), 1) if with_cap else 0.0
    total_storage_maf = round(sum(r["storageAf"] for r in all_reservoirs if r["storageAf"]) / 1_000_000.0, 2)

    res_payload = {
        "fetchedAt": fetched_at,
        "source": "USGS Water Services (NWIS) & California DWR CDEC",
        "totalReservoirs": len(all_reservoirs),
        "statesCovered": len({r["state"] for r in all_reservoirs}),
        "avgPercentCapacity": avg_pct,
        "trackedStorageMaf": total_storage_maf,
        "reservoirs": all_reservoirs,
    }

    drought_payload = fetch_drought_monitor(today)

    os.makedirs(API_DIR, exist_ok=True)
    with open(OUT_RESERVOIRS_SRC, "w", encoding="utf-8") as f:
        json.dump(res_payload, f, separators=(",", ":"))
    with open(os.path.join(API_DIR, "reservoirs.json"), "w", encoding="utf-8") as f:
        json.dump(res_payload, f, separators=(",", ":"))

    with open(OUT_DROUGHT_SRC, "w", encoding="utf-8") as f:
        json.dump(drought_payload, f, separators=(",", ":"))
    with open(os.path.join(API_DIR, "drought-monitor.json"), "w", encoding="utf-8") as f:
        json.dump(drought_payload, f, separators=(",", ":"))

    print(
        f"MILESTONE 2 SYNC COMPLETE: {len(all_reservoirs)} reservoirs across {res_payload['statesCovered']} states "
        f"({total_storage_maf} MAF tracked storage, avg {avg_pct}% capacity) | "
        f"USDM: {drought_payload['statesCount']} states + {drought_payload['topCountiesCount']} counties"
    )


if __name__ == "__main__":
    main()

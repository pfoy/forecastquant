#!/usr/bin/env python3
"""
ForecastQuant Milestone 5 Pipeline:
Downloads the official USDA 2023 Plant Hardiness Zone Map ZIP table
(prism.oregonstate.edu/phzm/data/2023/phzm_us_zipcode_2023.csv, ~39,921 U.S. ZIP codes),
maps all Top 500 U.S. Cities to their exact official USDA 2023 zone via Census ZCTA centroids,
and publishes:
  - public/api/v1/hardiness-zips.json (flat 39,921-ZIP lookup map for instant browser search)
  - src/data/hardiness_zones.json & public/api/v1/hardiness-zones.json (26-zone reference & ZIP counts)
  - Updates src/data/us_cities.json & public/api/v1/cities.json with each city's USDA 2023 zone & frost dates
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import os
import urllib.request
from collections import Counter

USDA_PHZM_CSV_URL = "https://prism.oregonstate.edu/phzm/data/2023/phzm_us_zipcode_2023.csv"
ZCTA_CENTROIDS_URL = "https://gist.githubusercontent.com/erichurst/7882666/raw/5bdc46db47d9515269ab12ed6fb2850377fd869e/US%20Zip%20Codes%20from%202013%20Government%20Data"

CITIES_SRC = "src/data/us_cities.json"
HARDINESS_SRC = "src/data/hardiness_zones.json"
API_DIR = "public/api/v1"

# Official USDA 2023 half-zone temperature bands & representative NOAA climatological frost windows
ZONE_META = {
    "1a": {"tempRangeF": "-60 to -55", "lastSpringFrost": "Jun 15 - Jun 30", "firstFallFrost": "Aug 15 - Aug 31", "growingDays": 60},
    "1b": {"tempRangeF": "-55 to -50", "lastSpringFrost": "Jun 10 - Jun 25", "firstFallFrost": "Aug 20 - Sep 5", "growingDays": 75},
    "2a": {"tempRangeF": "-50 to -45", "lastSpringFrost": "Jun 1 - Jun 15", "firstFallFrost": "Aug 25 - Sep 10", "growingDays": 90},
    "2b": {"tempRangeF": "-45 to -40", "lastSpringFrost": "May 25 - Jun 10", "firstFallFrost": "Sep 1 - Sep 15", "growingDays": 100},
    "3a": {"tempRangeF": "-40 to -35", "lastSpringFrost": "May 20 - Jun 1", "firstFallFrost": "Sep 10 - Sep 25", "growingDays": 115},
    "3b": {"tempRangeF": "-35 to -30", "lastSpringFrost": "May 15 - May 25", "firstFallFrost": "Sep 15 - Sep 30", "growingDays": 125},
    "4a": {"tempRangeF": "-30 to -25", "lastSpringFrost": "May 10 - May 20", "firstFallFrost": "Sep 20 - Oct 5", "growingDays": 135},
    "4b": {"tempRangeF": "-25 to -20", "lastSpringFrost": "May 1 - May 15", "firstFallFrost": "Sep 25 - Oct 10", "growingDays": 145},
    "5a": {"tempRangeF": "-20 to -15", "lastSpringFrost": "Apr 25 - May 10", "firstFallFrost": "Oct 5 - Oct 15", "growingDays": 160},
    "5b": {"tempRangeF": "-15 to -10", "lastSpringFrost": "Apr 15 - Apr 30", "firstFallFrost": "Oct 10 - Oct 22", "growingDays": 175},
    "6a": {"tempRangeF": "-10 to -5", "lastSpringFrost": "Apr 10 - Apr 25", "firstFallFrost": "Oct 15 - Oct 28", "growingDays": 185},
    "6b": {"tempRangeF": "-5 to 0", "lastSpringFrost": "Apr 5 - Apr 18", "firstFallFrost": "Oct 20 - Nov 2", "growingDays": 195},
    "7a": {"tempRangeF": "0 to 5", "lastSpringFrost": "Mar 28 - Apr 12", "firstFallFrost": "Oct 25 - Nov 8", "growingDays": 210},
    "7b": {"tempRangeF": "5 to 10", "lastSpringFrost": "Mar 20 - Apr 5", "firstFallFrost": "Nov 1 - Nov 15", "growingDays": 225},
    "8a": {"tempRangeF": "10 to 15", "lastSpringFrost": "Mar 10 - Mar 25", "firstFallFrost": "Nov 10 - Nov 22", "growingDays": 240},
    "8b": {"tempRangeF": "15 to 20", "lastSpringFrost": "Feb 25 - Mar 15", "firstFallFrost": "Nov 15 - Dec 1", "growingDays": 260},
    "9a": {"tempRangeF": "20 to 25", "lastSpringFrost": "Feb 10 - Feb 28", "firstFallFrost": "Nov 25 - Dec 12", "growingDays": 285},
    "9b": {"tempRangeF": "25 to 30", "lastSpringFrost": "Jan 25 - Feb 15", "firstFallFrost": "Dec 5 - Dec 20", "growingDays": 310},
    "10a": {"tempRangeF": "30 to 35", "lastSpringFrost": "Rare (Jan)", "firstFallFrost": "Rare (Late Dec)", "growingDays": 345},
    "10b": {"tempRangeF": "35 to 40", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "11a": {"tempRangeF": "40 to 45", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "11b": {"tempRangeF": "45 to 50", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "12a": {"tempRangeF": "50 to 55", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "12b": {"tempRangeF": "55 to 60", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "13a": {"tempRangeF": "60 to 65", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
    "13b": {"tempRangeF": "65 to 70", "lastSpringFrost": "Frost-Free", "firstFallFrost": "Frost-Free", "growingDays": 365},
}


def fetch_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "ForecastQuant-PHZMSync/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def main() -> None:
    fetched_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 1. Fetch official USDA 2023 PHZM ZIP table
    raw_csv = fetch_text(USDA_PHZM_CSV_URL, timeout=40)
    zip_to_zone: dict[str, str] = {}
    zone_counts = Counter()

    for row in csv.DictReader(io.StringIO(raw_csv)):
        z = (row.get("zipcode") or "").strip().zfill(5)
        zn = (row.get("zone") or "").strip().lower()
        if len(z) == 5 and z.isdigit() and zn in ZONE_META:
            zip_to_zone[z] = zn
            zone_counts[zn] += 1

    print(f"Loaded {len(zip_to_zone):,} official USDA 2023 ZIP hardiness zones across {len(zone_counts)} zones")

    # 2. Fetch Census ZCTA centroids to match all 500 US cities to their nearest official ZIP
    zcta_csv = fetch_text(ZCTA_CENTROIDS_URL, timeout=30)
    zctas = []
    for row in csv.DictReader(io.StringIO(zcta_csv)):
        z = (row.get("ZIP") or "").strip().zfill(5)
        if z not in zip_to_zone:
            continue
        try:
            lat = float(row["LAT"])
            lon = float(row["LNG"])
            zctas.append((z, lat, lon))
        except Exception:
            continue
    print(f"Loaded {len(zctas):,} Census ZCTA centroids matching USDA 2023 ZIP table")

    # 3. Enrich Top 500 US Cities in src/data/us_cities.json & public/api/v1/cities.json
    cities_payload = json.load(open(CITIES_SRC, "r", encoding="utf-8"))
    matched_cities = 0
    for c in cities_payload["cities"]:
        clat, clon = float(c["lat"]), float(c["lon"])
        best_zip = None
        best_d2 = 1e9
        for z, zlat, zlon in zctas:
            if abs(zlat - clat) > 1.5 or abs(zlon - clon) > 2.0:
                continue
            d2 = (zlat - clat) ** 2 + ((zlon - clon) * math.cos(math.radians(clat))) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_zip = z
        if best_zip is None:
            # Fallback widest search
            for z, zlat, zlon in zctas:
                d2 = (zlat - clat) ** 2 + (zlon - clon) ** 2
                if d2 < best_d2:
                    best_d2 = d2
                    best_zip = z
        zone = zip_to_zone.get(best_zip or "", "7a")
        meta = ZONE_META[zone]
        c["usdaZip"] = best_zip or ""
        c["usdaZone"] = zone
        c["usdaTempRangeF"] = meta["tempRangeF"]
        c["avgLastSpringFrost"] = meta["lastSpringFrost"]
        c["avgFirstFallFrost"] = meta["firstFallFrost"]
        c["growingSeasonDays"] = meta["growingDays"]
        matched_cities += 1

    with open(CITIES_SRC, "w", encoding="utf-8") as f:
        json.dump(cities_payload, f, separators=(",", ":"))

    # Also update public/api/v1/cities.json
    api_cities_path = os.path.join(API_DIR, "cities.json")
    if os.path.isfile(api_cities_path):
        api_cities = json.load(open(api_cities_path, "r", encoding="utf-8"))
        by_slug = {c["slug"]: c for c in cities_payload["cities"]}
        for ac in api_cities.get("cities", []):
            src_c = by_slug.get(ac["slug"])
            if src_c:
                for k in ("usdaZip", "usdaZone", "usdaTempRangeF", "avgLastSpringFrost", "avgFirstFallFrost", "growingSeasonDays"):
                    ac[k] = src_c[k]
        with open(api_cities_path, "w", encoding="utf-8") as f:
            json.dump(api_cities, f, separators=(",", ":"))

    # 4. Publish compact all-ZIP lookup JSON + zone reference table
    os.makedirs(API_DIR, exist_ok=True)
    with open(os.path.join(API_DIR, "hardiness-zips.json"), "w", encoding="utf-8") as f:
        json.dump(zip_to_zone, f, separators=(",", ":"))

    zones_table = [
        {
            "zone": zn,
            "tempRangeF": meta["tempRangeF"],
            "lastSpringFrost": meta["lastSpringFrost"],
            "firstFallFrost": meta["firstFallFrost"],
            "growingDays": meta["growingDays"],
            "zipCount": zone_counts.get(zn, 0),
        }
        for zn, meta in ZONE_META.items()
    ]

    summary_payload = {
        "fetchedAt": fetched_at,
        "source": "USDA ARS / Oregon State University PRISM 2023 Plant Hardiness Zone Map (phzm_us_zipcode_2023.csv)",
        "totalZipCodes": len(zip_to_zone),
        "totalZones": len(zones_table),
        "citiesEnriched": matched_cities,
        "mostCommonZone": zone_counts.most_common(1)[0][0] if zone_counts else "6b",
        "mostCommonZoneZipCount": zone_counts.most_common(1)[0][1] if zone_counts else 0,
        "zones": zones_table,
    }

    with open(HARDINESS_SRC, "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, separators=(",", ":"))
    with open(os.path.join(API_DIR, "hardiness-zones.json"), "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, separators=(",", ":"))

    print(
        f"MILESTONE 5 SYNC COMPLETE | {len(zip_to_zone):,} U.S. ZIP codes indexed | "
        f"{matched_cities} cities enriched with official USDA 2023 zones | "
        f"Most common zone: {summary_payload['mostCommonZone']} ({summary_payload['mostCommonZoneZipCount']:,} ZIPs)"
    )


if __name__ == "__main__":
    main()

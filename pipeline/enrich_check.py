#!/usr/bin/env python3
"""ForecastQuant pre-publish enrichment advisor (MLQ.ai enrich_check parity, owner 2026-12-17:
"tables/cover photos are table stakes ... not ALL of them, only if relevant, check mlq").

Deterministic, no network, advisory (exit 0). For each slug (or --since ISO date) it reads src/data/news.json and
flags where a story that obviously calls for a richer visual only has a table (or nothing):

  FIGURE  story type has an official graphic product (WPC/SPC/NHC/CPC/SWPC/USGS/USDM/NWS) and none is attached
  CHART   a table has a numeric column with >= 4 rows (a ranking, sequence or trend) and there is no chart
  AGENDA  the body is about timing (arrival, peak, window, hour-by-hour) and there is no agenda
  EMBED   reminder that an official X/YouTube post can replace paraphrase (only when the story quotes an agency
          "posted"/"said on X"), never forced
  COVER   no cover image

Usage:
  python3 pipeline/enrich_check.py <slug> [<slug> ...]
  python3 pipeline/enrich_check.py --since 2026-12-16
The desk runs it after the writers (AUTORUN step 4c) and sends flagged stories back (or patches them) before
stamp_live. A flag is a prompt, not a rule: if the product does not exist for this story, say "none (why)".
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEWS = ROOT / "src/data/news.json"

# story-type -> (regex on title+excerpt+body, suggested official graphic)
FIGURE_RULES = [
    (r"\b(snow|blizzard|lake[- ]effect|winter storm|ice storm|freezing rain)\b",
     "WPC winter probability map (wpc.ncep.noaa.gov/wwd/) or the NWS office 'weather story'/'expected snowfall' "
     "graphic (weather.gov/<office>), or NOHRSC snow depth map"),
    (r"\b(tornado|severe storm|severe weather|derecho|hail|damaging wind)\b",
     "SPC Day 1-3 outlook map (spc.noaa.gov/products/outlook/) or the NWS damage-survey track map"),
    (r"\b(hurricane|tropical storm|typhoon|cyclone)\b",
     "NHC cone graphic or JTWC warning graphic"),
    (r"\b(atmospheric river|flood watch|flash flood|excessive rain|king tide|coastal flood)\b",
     "WPC excessive rainfall outlook / QPF map, CW3E AR forecast, or NOAA tide prediction plot"),
    (r"\b(earthquake|quake|aftershock|tsunami)\b",
     "USGS ShakeMap / PAGER image from the event page, or a magnitude-sequence chart from earthquakes.json"),
    (r"\b(volcano|eruption|lava)\b", "USGS/HVO/AVO official photo or webcam still (credited)"),
    (r"\b(aurora|northern lights|geomagnetic|solar flare|cme|kp)\b",
     "SWPC aurora 30-min/tonight-tomorrow forecast image or a Kp chart from space_weather.json"),
    (r"\b(outlook|cpc|el ni[nñ]o|la ni[nñ]a|enso|polar vortex)\b",
     "CPC outlook map (30day/off14_*.gif, 610day, 814day) or ENSO plume"),
    (r"\b(drought)\b", "US Drought Monitor map (droughtmonitor.unl.edu/data/png/<date>/<date>_usdm.png)"),
    (r"\b(heat wave|record high|record low|freeze warning|cold blast|arctic air|wind chill)\b",
     "WPC/CPC hazards map or a chart of observed vs record values"),
    (r"\b(high wind|wind warning|gusts?)\b", "NWS office graphic or a gusts hbar chart from LSR/PNS"),
]
TIMING = re.compile(r"\b(arriv\w*|timing|peak\w*|window|hour[- ]by[- ]hour|tonight|overnight|kickoff|"
                    r"between \d{1,2}(:\d\d)? ?[ap]\.?m)", re.I)
EMBED_HINT = re.compile(r"\b(posted on X|said on X|on its X account|in a post on X|tweeted|YouTube briefing)\b", re.I)
NUM = re.compile(r"^-?[\d,.]+\s*(in|ft|mph|kt|F|C|%|mm|cm|km|m|°F|°C)?$|^M?\d+(\.\d+)?$")


def kinds(s):
    out = []
    for e in s.get("exhibits") or []:
        k = [x for x in e if x != "after"]
        out.append(k[0] if k else "?")
    return out


def numeric_table(e):
    t = e.get("table") or {}
    rows = t.get("rows") or []
    if len(rows) < 4:
        return False
    ncols = max(len(r) for r in rows)
    for c in range(1, ncols):
        vals = [str(r[c]).strip() for r in rows if c < len(r)]
        if sum(1 for v in vals if NUM.match(v.replace("about ", "").replace("~", ""))) >= 4:
            return True
    return False


def check(s):
    flags = []
    ks = kinds(s)
    text = " ".join([s.get("title", ""), s.get("excerpt", "")] + (s.get("body") or []))
    head = " ".join([s.get("title", ""), s.get("excerpt", "")]).lower()  # story type from title + excerpt only
    if not s.get("image"):
        flags.append("COVER   no cover image")
    if "figure" not in ks:
        for rx, hint in FIGURE_RULES:
            if re.search(rx, head):
                flags.append(f"FIGURE  table-only on a story with an official graphic: {hint}")
                break
    if "chart" not in ks and any(numeric_table(e) for e in s.get("exhibits") or []):
        flags.append("CHART   a table has >=4 numeric rows: add a chart (hbar ranking / bar from zero / line over "
                     "time) from the same cited numbers")
    future = re.search(r"\b(tonight|tomorrow|monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend|"
                       r"dec\.? \d+|peak|watch|forecast)\b", head)
    if "agenda" not in ks and future and len(TIMING.findall(" ".join(s.get("body") or []))) >= 5:
        flags.append("AGENDA  timing-heavy story: add an agenda (arrival / peak / end, local time + zone)")
    if "embed" not in ks and EMBED_HINT.search(text):
        flags.append("EMBED   story paraphrases an official post: embed the original X/YouTube post instead")
    if len(ks) <= 1 and len(" ".join(s.get("body") or []).split()) > 700:
        flags.append(f"DEPTH   {len(' '.join(s.get('body') or []).split())} words with {len(ks)} visual(s): long "
                     "pieces usually carry 2-3 (figure + table/chart)")
    return ks, flags


def main(argv):
    data = json.loads(NEWS.read_text())
    items = data if isinstance(data, list) else data.get("items", [])
    if argv[:1] == ["--since"]:
        sel = [s for s in items if str(s.get("publishedAt", "")) >= argv[1] or s.get("publishedAt") == "PENDING"]
    else:
        want = set(argv)
        sel = [s for s in items if s["slug"] in want]
    flagged = 0
    for s in sel:
        ks, flags = check(s)
        if flags:
            flagged += 1
            print(f"\n{s['slug']}  [{', '.join(ks) or 'no visuals'}]")
            for f in flags:
                print("  " + f)
    print(f"\n{flagged}/{len(sel)} stories flagged (advisory; 'none (why)' is a valid answer)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(0)
    main(sys.argv[1:])

#!/usr/bin/env python3
"""Gather leads for one ForecastQuant newsroom slot (official layer first, outlets as demand/dupe signal).

  python3 pipeline/desk_scan.py <run_dir> [--hours 6]

Writes <run_dir>/leads.md (+ raw JSON) and prints it. Official layer (cite these, at the exact product page):
  - NWS active alerts (api.weather.gov): counts by event, every Extreme/Severe warning headline, PDS/emergency flags
  - SPC: convective outlooks, watches, mesoscale discussions (RSS) + yesterday/today storm reports (CSV counts)
  - NHC CurrentStorms.json + Atlantic/East Pacific RSS, JTWC (West Pacific/Indian Ocean) RSS
  - USGS: significant quakes (week) and M4.5+ (window) with PAGER alert, felt reports, tsunami flag
  - USGS HANS elevated volcanoes, Smithsonian GVP weekly volcanic activity report
  - NTWC/PTWC tsunami messages (tsunami.gov Atom)
  - SWPC alerts/watches/warnings in the window (alerts.json) + NOAA scales
  - FEMA disaster declarations (OpenFEMA) in the last 3 days
  - NOAA news releases, Copernicus Climate Change Service, NASA science feed (filtered to Earth/Sun)
Demand + "already shipped elsewhere" check only (never cite): Space.com, EarthSky, Severe Weather Europe, Yale
Climate Connections, Live Science, Carbon Brief, Google News weather search.
Our own newest titles (src/data/news.json) close the file so nothing is written twice.
Every source that fails is listed on the "health" line; a failure is reported, never worked around.
"""
from __future__ import annotations

import csv
import datetime as dt
import email.utils
import html
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {'User-Agent': '(ForecastQuant newsroom, editorial@forecastquant.com)', 'Accept': '*/*'}
NOW = dt.datetime.now(dt.timezone.utc)

OFFICIAL_RSS = {
    'SPC outlooks': 'https://www.spc.noaa.gov/products/spcacrss.xml',
    'SPC watches': 'https://www.spc.noaa.gov/products/spcwwrss.xml',
    'SPC mesoscale discussions': 'https://www.spc.noaa.gov/products/spcmdrss.xml',
    'NHC Atlantic': 'https://www.nhc.noaa.gov/index-at.xml',
    'NHC East Pacific': 'https://www.nhc.noaa.gov/index-ep.xml',
    'JTWC (W Pacific / Indian Ocean)': 'https://www.metoc.navy.mil/jtwc/rss/jtwc.rss',
    'Tsunami NTWC (US/Canada)': 'https://www.tsunami.gov/events/xml/PAAQAtom.xml',
    'Tsunami PTWC (Pacific)': 'https://www.tsunami.gov/events/xml/PHEBAtom.xml',
    'Smithsonian GVP weekly volcano report': 'https://volcano.si.edu/news/WeeklyVolcanoRSS.xml',
    'NOAA news releases': 'https://www.noaa.gov/news-release/rss.xml',
    'NOAA all news': 'https://www.noaa.gov/rss.xml',
    'Copernicus C3S': 'https://climate.copernicus.eu/rss.xml',
    'NASA science': 'https://science.nasa.gov/feed/',
    'NASA Earth Observatory hazards': 'https://earthobservatory.nasa.gov/feeds/natural-hazards.rss',
    'climate.gov ENSO blog': 'https://www.climate.gov/feeds/news-features/enso.rss',
}
OUTLET_RSS = {
    'Space.com': 'https://www.space.com/feeds/all',
    'EarthSky': 'https://earthsky.org/feed/',
    'Severe Weather Europe': 'https://www.severe-weather.eu/feed/',
    'Yale Climate Connections': 'https://yaleclimateconnections.org/feed/',
    'Live Science': 'https://www.livescience.com/feeds/all',
    'Carbon Brief': 'https://www.carbonbrief.org/feed/',
    'GN weather': 'https://news.google.com/rss/search?q=(weather+OR+storm+OR+snow+OR+tornado+OR+earthquake+OR+aurora)+when:1d&hl=en-US&gl=US&ceid=US:en',
}
# Broad feeds are filtered to our beats
BEAT = re.compile(r'weather|storm|snow|blizzard|ice|tornado|hurricane|typhoon|cyclone|flood|rain|drought|heat|cold|'
                  r'wind|wildfire|fire weather|climate|el ni|la ni|enso|temperature|record|earthquake|quake|tsunami|'
                  r'volcan|erupt|aurora|northern lights|solar|geomagnetic|sun|meteor|eclipse|comet|noaa|nws|forecast|'
                  r'atmospheric river|polar vortex|frost|freeze|hail|lightning', re.I)
BROAD = {'NOAA all news', 'NASA science', 'Space.com', 'Live Science', 'Carbon Brief', 'EarthSky'}


def get(url: str, timeout: int = 30) -> bytes:
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def getj(url: str, timeout: int = 30):
    return json.loads(get(url, timeout))


def when(s: str) -> dt.datetime | None:
    s = (s or '').strip()
    for f in (email.utils.parsedate_to_datetime, lambda x: dt.datetime.fromisoformat(x.replace('Z', '+00:00'))):
        try:
            t = f(s)
            return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        except Exception:  # noqa: BLE001
            pass
    return None


def rss(url: str, since: dt.datetime, undated: bool = False) -> list[tuple[dt.datetime, str, str]]:
    """Items newer than `since`. undated=True: items without a date take the channel's pubDate (GVP weekly)."""
    t = get(url).decode('utf-8', 'ignore')
    cm = re.search(r'<pubDate>(.*?)</pubDate>', t.split('<item', 1)[0])
    chan = when(cm[1]) if cm else None
    out = []
    for it in re.findall(r'<item\b.*?</item>|<entry\b.*?</entry>', t, re.S):
        def g(*ks: str) -> str:
            for k in ks:
                m = re.search(rf'<{k}\b[^>]*>(.*?)</{k}>', it, re.S)
                if m:
                    return html.unescape(re.sub(r'<!\[CDATA\[|\]\]>|<[^>]+>', '', m[1])).strip()
            return ''
        link = g('link') or (re.search(r'<link[^>]*href="([^"]+)"', it) or [None, ''])[1]
        d = when(g('pubDate', 'updated', 'published', 'dc:date')) or (chan if undated else None)
        if 'season runs from' in g('title'):
            continue  # NHC off-season boilerplate
        if d and d >= since:
            out.append((d, re.sub(r'\s+', ' ', g('title')), link))
    return out


def section(title: str, rows: list[str]) -> list[str]:
    return [f'## {title}', *(rows or ['- (none)']), '']


def nws_alerts(run: Path) -> tuple[list[str], str]:
    feats = getj('https://api.weather.gov/alerts/active?status=actual&message_type=alert,update', 60)['features']
    (run / 'nws_alerts.json').write_text(json.dumps([f['properties'] for f in feats])[:5_000_000])
    by = Counter(f['properties']['event'] for f in feats)
    rows = ['- counts: ' + ', '.join(f'{e} {n}' for e, n in by.most_common(25))]
    big = [f['properties'] for f in feats if f['properties'].get('severity') in ('Extreme', 'Severe')]
    flag = re.compile(r'particularly dangerous|emergency|catastrophic|life-threatening|considerable|destructive', re.I)
    seen = set()
    for p in sorted(big, key=lambda p: (p['severity'] != 'Extreme', p['event'])):
        key = (p['event'], p.get('senderName'))
        if key in seen:
            continue
        seen.add(key)
        txt = f"{p.get('headline') or ''} {p.get('description') or ''}"
        hot = ' **FLAG**' if flag.search(txt) else ''
        rows.append(f"- [{p['severity']}] {p['event']} | {p.get('senderName')} | {(p.get('areaDesc') or '')[:110]} | "
                    f"expires {(p.get('expires') or '')[:16]}{hot} | {p.get('@id') or p.get('id')}")
        if len(rows) > 45:
            rows.append('- (truncated; full list in nws_alerts.json)')
            break
    return rows, f'ok {len(feats)} alerts'


def spc_reports() -> tuple[list[str], str]:
    rows = []
    for day in ('yesterday', 'today'):
        url = f'https://www.spc.noaa.gov/climo/reports/{day}_filtered.csv'
        t = get(url).decode('utf-8', 'ignore')
        # the CSV holds three blocks (tornado, wind, hail), each with its own header line
        counts, states, block = Counter(), Counter(), None
        for line in t.splitlines():
            if line.startswith('Time,'):
                block = {'F_Scale': 'tornado', 'Speed': 'wind', 'Size': 'hail'}.get(line.split(',')[1], '?')
                continue
            if block and line.strip():
                counts[block] += 1
                parts = next(csv.reader(io.StringIO(line)))
                if len(parts) > 4:
                    states[parts[4]] += 1
        rows.append(f"- {day}: tornado {counts['tornado']}, wind {counts['wind']}, hail {counts['hail']}"
                    + (f" | top states {', '.join(f'{s} {n}' for s, n in states.most_common(5))}" if states else '')
                    + f' | https://www.spc.noaa.gov/climo/reports/{day}.html')
    return rows, 'ok'


def nhc_storms() -> tuple[list[str], str]:
    storms = getj('https://www.nhc.noaa.gov/CurrentStorms.json').get('activeStorms', [])
    rows = [f"- {s.get('classification')} {s.get('name')} | {s.get('intensity')} kt, {s.get('pressure')} mb | "
            f"{s.get('latitude')} {s.get('longitude')} | moving {s.get('movementDir')} deg at {s.get('movementSpeed')} kt | "
            f"{(s.get('publicAdvisory') or {}).get('url', '')}" for s in storms]
    return rows, f'ok {len(storms)} active'


def quakes(since: dt.datetime) -> tuple[list[str], str]:
    sig = getj('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_week.geojson')['features']
    m45 = getj('https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.geojson')['features']
    seen, rows = set(), []
    for tag, feats in (('SIGNIFICANT', sig), ('M4.5+', m45)):
        for f in sorted(feats, key=lambda f: -(f['properties']['mag'] or 0)):
            p = f['properties']
            t = dt.datetime.fromtimestamp(p['time'] / 1000, dt.timezone.utc)
            if f['id'] in seen or (tag == 'M4.5+' and t < since):
                continue
            seen.add(f['id'])
            depth = f['geometry']['coordinates'][2]
            extra = ' '.join(x for x in (
                f"PAGER {p['alert']}" if p.get('alert') else '', 'TSUNAMI-FLAG' if p.get('tsunami') else '',
                f"felt {p['felt']}" if p.get('felt') else '', f"MMI {p['mmi']}" if p.get('mmi') else '') if x)
            rows.append(f"- [{tag}] {t:%m-%d %H:%M}Z M{p['mag']} {p['place']} | depth {depth:.0f} km | {extra} | {p['url']}")
    return rows, f'ok {len(sig)} significant/wk, {len(m45)} M4.5+/day'


def volcanoes() -> tuple[list[str], str]:
    v = getj('https://volcanoes.usgs.gov/hans-public/api/volcano/getElevatedVolcanoes')
    rows = [f"- {x.get('volcano_name')} | {x.get('alert_level')}/{x.get('color_code')} | {x.get('obs_fullname') or x.get('obs_abbr')} | "
            f"since {(x.get('sent_utc') or x.get('notice_date') or '')[:16]} | {x.get('notice_url') or x.get('volcano_url') or ''}"
            for x in v]
    return rows, f'ok {len(v)} elevated'


def swpc(since: dt.datetime) -> tuple[list[str], str]:
    al = getj('https://services.swpc.noaa.gov/products/alerts.json')
    rows = []
    for a in al:
        t = when((a.get('issue_datetime') or '').replace(' ', 'T') + 'Z')
        if not t or t < since:
            continue
        msg = a.get('message', '')
        head = next((l.strip() for l in msg.splitlines() if re.match(r'^(WATCH|WARNING|ALERT|SUMMARY|EXTENDED WARNING|CANCEL)', l.strip())), msg[:80])
        scale = re.findall(r'NOAA Scale: ([GRS]\d)', msg)
        rows.append(f"- {t:%m-%d %H:%M}Z {head[:120]}{' | scale ' + ','.join(scale) if scale else ''} | "
                    'https://www.swpc.noaa.gov/products/alerts-watches-and-warnings')
    try:
        sc = getj('https://services.swpc.noaa.gov/products/noaa-scales.json')
        cur = sc.get('0', {})
        rows.insert(0, f"- NOAA scales now: R{cur.get('R', {}).get('Scale')} S{cur.get('S', {}).get('Scale')} G{cur.get('G', {}).get('Scale')}; "
                       f"tomorrow G{sc.get('1', {}).get('G', {}).get('Scale')}, day 3 G{sc.get('2', {}).get('G', {}).get('Scale')}")
    except Exception:  # noqa: BLE001
        pass
    return rows, f'ok {len(rows)}'


def fema() -> tuple[list[str], str]:
    since = (NOW - dt.timedelta(days=3)).strftime('%Y-%m-%dT00:00:00.000Z')
    q = urllib.parse.urlencode({'$filter': f"declarationDate ge '{since}'", '$orderby': 'declarationDate desc', '$top': 200})
    d = getj(f'https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries?{q}')['DisasterDeclarationsSummaries']
    by = {}
    for r in d:
        by.setdefault(r['disasterNumber'], r)
    rows = [f"- {r['declarationDate'][:10]} {r['declarationType']}-{r['disasterNumber']} {r['state']} {r['incidentType']} | "
            f"{r['declarationTitle']} | https://www.fema.gov/disaster/{r['disasterNumber']}" for r in by.values()]
    return rows, f'ok {len(by)}'


def gdacs() -> tuple[list[str], str]:
    d = getj('https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=EQ,TC,FL,VO,WF,DR'
             '&alertlevel=Orange;Red')
    rows = []
    for f in d.get('features', []):
        p = f['properties']
        if (p.get('todate') or '')[:10] < f'{NOW - dt.timedelta(days=4):%Y-%m-%d}':
            continue
        if p.get('eventtype') == 'DR' and (p.get('fromdate') or '')[:10] < f'{NOW - dt.timedelta(days=30):%Y-%m-%d}':
            continue  # long-running droughts: not news unless newly declared
        rows.append(f"- [{p.get('alertlevel')}] {p.get('name')[:60]} | {(p.get('country') or '')[:60]} | {p.get('fromdate', '')[:10]} to "
                    f"{p.get('todate', '')[:16]} | {(p.get('severitydata') or {}).get('severitytext', '')[:90]} | "
                    f"{(p.get('url') or {}).get('report', 'https://www.gdacs.org/')}")
    return rows, f'ok {len(rows)} orange/red'


def wildfires() -> tuple[list[str], str]:
    q = ('https://services9.arcgis.com/RHVPKKiFTONKtxq3/arcgis/rest/services/USA_Wildfires_v1/FeatureServer/0/query?'
         + urllib.parse.urlencode({'where': 'IncidentSize>=5000 AND (PercentContained<90 OR PercentContained IS NULL)',
                                   'outFields': 'IncidentName,IncidentSize,PercentContained,POOState,FireDiscoveryDateTime',
                                   'orderByFields': 'IncidentSize DESC', 'f': 'json', 'resultRecordCount': 15}))
    feats = getj(q).get('features', [])
    rows = [f"- {a['IncidentName']} ({a.get('POOState', '')}) {a.get('IncidentSize') or 0:,.0f} acres, "
            f"{a.get('PercentContained') if a.get('PercentContained') is not None else '?'}% contained | https://www.nifc.gov/fire-information/nfn"
            for a in (f['attributes'] for f in feats)]
    return rows, f'ok {len(rows)} large fires'


def cpc_and_drought() -> tuple[list[str], str]:
    rows = []
    t = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', get('https://www.cpc.ncep.noaa.gov/products/predictions/610day/fxus06.html').decode('utf-8', 'ignore')))
    m = re.search(r"(\d{3,4} [AP]M E[SD]T \w{3} \w+ \d{1,2} \d{4})", t)
    rows.append(f"- CPC 6-10/8-14 day discussion issued {m[1] if m else '?'} | https://www.cpc.ncep.noaa.gov/products/predictions/610day/fxus06.html")
    try:
        end = NOW.date(); start = end - dt.timedelta(days=14)
        csvt = get('https://usdmdataservices.unl.edu/api/USStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=total'
                   f'&startdate={start:%m/%d/%Y}&enddate={end:%m/%d/%Y}&statisticsType=1').decode().splitlines()
        rows.append(f'- US Drought Monitor (area %, latest rows): {" || ".join(csvt[1:3])} | https://droughtmonitor.unl.edu/')
    except Exception as e:  # noqa: BLE001
        rows.append(f'- Drought Monitor error {str(e)[:50]}')
    try:
        g = getj('https://ir.eia.gov/ngs/wngsr.json')
        rows.append(f"- EIA gas storage: {json.dumps(g)[:220]} | https://ir.eia.gov/ngs/ngs.html")
    except Exception as e:  # noqa: BLE001
        rows.append(f'- EIA storage error {str(e)[:50]}')
    return rows, 'ok'


def main() -> None:
    run = Path(sys.argv[1])
    run.mkdir(parents=True, exist_ok=True)
    hours = int(sys.argv[sys.argv.index('--hours') + 1]) if '--hours' in sys.argv else 6
    since = NOW - dt.timedelta(hours=hours)
    lines = [f'# ForecastQuant leads {NOW:%Y-%m-%d %H:%M} UTC (window {hours}h, since {since:%m-%d %H:%M}Z)', '']
    health: dict[str, str] = {}

    jobs = {
        'NWS active alerts (Extreme/Severe listed)': lambda: nws_alerts(run),
        'SPC storm reports': spc_reports,
        'NHC active storms': nhc_storms,
        'USGS earthquakes': lambda: quakes(since),
        'USGS elevated volcanoes (HANS)': volcanoes,
        'SWPC alerts/watches/warnings in window': lambda: swpc(since),
        'FEMA declarations (3 days)': fema,
        'GDACS global Orange/Red alerts (4 days)': gdacs,
        'NIFC large US wildfires': wildfires,
        'CPC outlook / Drought Monitor / EIA storage': cpc_and_drought,
    }
    with ThreadPoolExecutor(8) as ex:
        futs = {k: ex.submit(f) for k, f in jobs.items()}
        feed_since = lambda n: since if 'GVP' not in n and 'Copernicus' not in n else NOW - dt.timedelta(days=7)  # noqa: E731
        rfuts = {n: ex.submit(rss, u, feed_since(n), 'GVP' in n) for n, u in {**OFFICIAL_RSS, **OUTLET_RSS}.items()}
        lines.append('# OFFICIAL LAYER (cite the exact product/event page)\n')
        for name, fu in futs.items():
            try:
                rows, h = fu.result()
                health[name.split(' (')[0]] = h
                lines += section(name, rows)
            except Exception as e:  # noqa: BLE001
                health[name.split(' (')[0]] = f'error {str(e)[:60]}'
        for group, feeds in (('OFFICIAL FEEDS', OFFICIAL_RSS), ('OUTLETS (demand/dupe signal only, never cite)', OUTLET_RSS)):
            lines.append(f'# {group}\n')
            for name in feeds:
                try:
                    items = rfuts[name].result()
                    if name in BROAD or name.startswith('GN'):
                        items = [i for i in items if BEAT.search(i[1])]
                    health[name] = f'ok {len(items)}'
                    lines += section(name, [f'- {d:%m-%d %H:%M}Z {t} | {l}' for d, t, l in items[:40]])
                except Exception as e:  # noqa: BLE001
                    health[name] = f'error {str(e)[:60]}'

    try:
        carry = (ROOT / 'pipeline' / 'carryover.txt').read_text().strip().splitlines()
        lines += section('Carryover (scheduled, write when OUT)', [f'- {c}' for c in carry if c.strip()])
    except FileNotFoundError:
        pass
    ours = json.loads((ROOT / 'src/data/news.json').read_text())
    lines += ['## Already on ForecastQuant (newest 30): a real new development is an UPDATE, not a new story']
    lines += [f"- {s['publishedAt'][:16]} [{s['category']}] {s['title']} | {s['slug']}" for s in ours[:30]]
    lines += ['', '== health: ' + '; '.join(f'{k}: {v}' for k, v in health.items())]
    (run / 'leads.md').write_text('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()

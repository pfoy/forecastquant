#!/usr/bin/env python3
"""ForecastQuant hits desk scanner (adapted from DollarQuant/MLQ.ai hits desk, 2026-12-14). Free feeds, no keys, no AI.

Weather hits share traits: a hazard people feel TODAY (snow, ice, tornado, quake, aurora, flood, heat, cold, power
out, flights cancelled), a place readers know (a big city, a state, a holiday trip), ONE striking number (inches,
mph, magnitude, Kp, degrees, customers without power) and surprise (record, first since, warning, emergency,
"northern lights as far south as"). Service angles ("where and when", "how much snow", "can you see the aurora
tonight") with the official number are the proven Discover shape.

Reads weather Discover machines (via Google News site searches where they have no RSS), Google News top + hit-shaped
search packs, and Google Trends US. Clusters the same story across sources (more sources = more velocity), scores
hit traits and marks coverage against src/data/news.json (last 30 days).
DEMAND signals only: never cite these sites; write from NWS/SPC/NHC/USGS/SWPC/FEMA products.

Usage: python3 pipeline/hitscan.py <W> [--hours 6] [--top 50]
"""

import argparse, collections, sys, urllib.parse, datetime as dt, gzip, html, json, re, time, urllib.request, zlib
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/130 Safari/537.36"
NOW = dt.datetime.now(dt.timezone.utc)
GN = "https://news.google.com/rss/search?q={}+when:1d&hl=en-US&gl=US&ceid=US:en"
FEEDS = {
    # weather Discover machines (no public RSS for most: Google News site search)
    "Weather.com": GN.format("site:weather.com"), "Fox Weather": GN.format("site:foxweather.com"),
    "AccuWeather": GN.format("site:accuweather.com"), "USA Today weather": GN.format("site:usatoday.com+weather"),
    "Newsweek weather": GN.format("site:newsweek.com+(weather+OR+storm+OR+snow+OR+aurora+OR+earthquake)"),
    "CBS weather": GN.format("site:cbsnews.com+(weather+OR+storm+OR+snow+OR+tornado)"),
    "WaPo weather": GN.format("site:washingtonpost.com+weather"),
    "Space.com": "https://www.space.com/feeds/all", "EarthSky": "https://earthsky.org/feed/",
    "ScienceAlert": "https://www.sciencealert.com/feed", "Live Science": "https://www.livescience.com/feeds.xml",
    "Daily Galaxy": "https://dailygalaxy.com/feed/", "Newsweek": "https://www.newsweek.com/rss",
    "NYPost weather": GN.format("site:nypost.com+(weather+OR+storm+OR+snow+OR+earthquake)"),
    "Weather Network": GN.format("site:theweathernetwork.com"),
    # general velocity
    "GN Top US": "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
    "Trends US": "https://trends.google.com/trending/rss?geo=US",
    # hit-shaped packs (last 24h)
    "GN winter": GN.format("(snow+OR+blizzard+OR+%22winter+storm%22+OR+%22ice+storm%22+OR+%22polar+vortex%22)"),
    "GN severe": GN.format("(tornado+OR+%22severe+storms%22+OR+derecho+OR+hail)"),
    "GN flood": GN.format("(%22flash+flood%22+OR+flooding+OR+%22atmospheric+river%22)"),
    "GN heat/cold": GN.format("(%22record+high%22+OR+%22record+low%22+OR+%22heat+wave%22+OR+%22arctic+blast%22+OR+%22wind+chill%22)"),
    "GN quake": GN.format("(earthquake+OR+tsunami+OR+eruption+OR+volcano)"),
    "GN aurora": GN.format("(%22northern+lights%22+OR+aurora+OR+%22solar+storm%22+OR+%22geomagnetic+storm%22+OR+%22solar+flare%22)"),
    "GN tropics": GN.format("(hurricane+OR+typhoon+OR+cyclone+OR+%22tropical+storm%22)"),
    "GN impacts": GN.format("(%22power+outages%22+OR+%22flights+canceled%22+OR+%22flights+cancelled%22+OR+%22school+closings%22)+weather"),
    "GN sky": GN.format("(%22meteor+shower%22+OR+eclipse+OR+supermoon+OR+comet)"),
}
HAZARD = (r"snow|blizzard|winter storm|ice storm|freezing rain|polar vortex|arctic|wind chill|frost|freeze|tornado|"
          r"derecho|severe storm|thunderstorm|hail|flood|flash flood|atmospheric river|heat wave|heat index|extreme heat|record (high|low) temp|record (cold|warmth|snow|rain)|"
          r"earthquake|quake|tsunami|eruption|volcano|lava|northern lights|aurora|solar (storm|flare)|geomagnetic|cme|"
          r"hurricane|typhoon|cyclone|tropical storm|wildfire|red flag|high wind|gust|nor'?easter|bomb cyclone|"
          r"meteor shower|eclipse|supermoon|comet|fog|whiteout|avalanche|mudslide|landslide|drought|el ni|la ni")
PLACE = (r"new york|nyc|chicago|los angeles|\bla\b|boston|philadelphia|washington|\bdc\b|atlanta|dallas|houston|denver|"
         r"seattle|portland|minneapolis|detroit|miami|phoenix|las vegas|san francisco|bay area|buffalo|pittsburgh|"
         r"cleveland|st\. louis|kansas city|nashville|charlotte|orlando|tampa|new orleans|salt lake|anchorage|"
         r"alaska|hawaii|california|texas|florida|colorado|midwest|northeast|southeast|great lakes|plains|"
         r"new england|east coast|west coast|i-\d+|interstate|christmas|holiday|thanksgiving|new year")
IMPACT = (r"power outage|without power|outages|flights? (cancel|delay)|cancell?ations|school(s)? (closed|closing|delay)|"
          r"roads?|travel|stranded|crash(es)?|pileup|evacuat|shelter|state of emergency|emergency|deaths?|killed|"
          r"injur|damage|destroyed|homes|warning|watch|advisory")
SURPRISE = (r"record|first|since \d{4}|in decades|rare|unusual|historic|strongest|biggest|worst|most|extreme|"
            r"dangerous|life-threatening|particularly dangerous|as far south|visible in|tonight|this weekend|"
            r"next week|surprise|sudden|rapid|bomb|whiteout|slam|blast|plunge|soar|surge")
NUM = r"(\d[\d,.]*\s?(inch|inches|in\.|feet|ft|mph|km/h|degrees|°|f\b|percent|%|customers|homes|flights|people|deaths|kp)|\bm ?\d\.\d|magnitude \d|kp ?\d|g[1-5]\b|category \d|cat \d|ef-?\d)"
JUNK = (r"wordle|connections|horoscope|quiz|podcast|newsletter|deal|% off|coupon|sale\b|best .* (jackets|boots|gear)|"
        r"review:|how to watch|nfl|nba|nhl|mlb|ncaa|score|betting|odds|recipe|stock|shares|crypto|bitcoin|"
        r"obituary|celebrity|kardashian|taylor swift")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=15) as r:
        raw, enc = r.read(), (r.headers.get("Content-Encoding") or "").lower()
    if raw[:2] == b"\x1f\x8b": raw = gzip.decompress(raw)
    elif enc == "deflate": raw = zlib.decompress(raw)
    return raw.decode("utf-8", "ignore")


def strip(s): return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>|<[^>]+>", "", s or "")).strip()


def when(s):
    s = (s or "").strip()
    for f in (parsedate_to_datetime, lambda x: dt.datetime.fromisoformat(x.replace("Z", "+00:00"))):
        try:
            t = f(s); return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        except Exception: pass
    return None


def feed(name, url, hours):
    xml, err = None, "error"
    for attempt in range(3):
        try:
            if "news.google.com" in url: time.sleep(1.5 * attempt + 0.4 * (hash(name) % 5))
            xml = get(url); break
        except Exception as e:
            err = f"error:{str(e)[:50]}"
            if "429" not in err: break
    if xml is None:
        return name, [], err
    out = []
    for blk in re.findall(r"<item\b.*?</item>|<entry\b.*?</entry>", xml, re.S)[:80]:
        t = re.search(r"<title[^>]*>(.*?)</title>", blk, re.S)
        l = re.search(r'<link[^>]*?href="([^"]+)"|<link[^>]*>(.*?)</link>', blk, re.S)
        d = re.search(r"<pubDate>(.*?)</pubDate>|<updated>(.*?)</updated>|<published>(.*?)</published>", blk, re.S)
        traffic = re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", blk)
        title = re.sub(r"\s+", " ", strip(t.group(1) if t else ""))
        if "news.google.com" in url: title = re.sub(r" - [^-]+$", "", title)
        ts = when(strip(next((g for g in (d.groups() if d else []) if g), "")))
        if not title or (ts and (NOW - ts).total_seconds() / 3600 > hours): continue
        if re.search(JUNK, title, re.I): continue
        # broad feeds: keep only our beats (Trends keeps everything: a weather term trending is the signal)
        if name in ("GN Top US", "Space.com", "EarthSky", "ScienceAlert", "Live Science", "Daily Galaxy", "Newsweek") \
                and not re.search(HAZARD, title, re.I): continue
        out.append(dict(src=name, title=title, url=strip((l.group(1) or l.group(2)) if l else ""),
                        age_h=round((NOW - ts).total_seconds() / 3600, 1) if ts else None,
                        traffic=strip(traffic.group(1)) if traffic else None))
    return name, out, f"ok {len(out)}" if out else "empty"


STOP = set("the a an and or of to in on for with at by from as is are was were be its it this that after over new says said us how what why your you will can could would has have just now get gets more than about into out up weather".split())
SYN = {"earthquake": "quake", "earthquakes": "quake", "quakes": "quake", "snowfall": "snow", "flakes": "snow",
       "storms": "storm", "tornadoes": "tornado", "warnings": "warning", "watches": "watch", "inches": "inch",
       "killed": "dead", "kills": "dead", "deaths": "dead", "died": "dead", "gusts": "gust", "winds": "wind",
       "aurora": "northern", "auroras": "northern", "borealis": "northern", "floods": "flood", "flooding": "flood"}
def toks(s): return {SYN.get(w, w) for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 2}


def score(title):
    t = title.lower(); s = 0; why = []
    if re.search(HAZARD, t): s += 2.5; why.append("hazard")
    if re.search(PLACE, t): s += 1.5; why.append("place")
    if re.search(IMPACT, t): s += 1; why.append("impact")
    if re.search(NUM, t, re.I): s += 1.5; why.append("number")
    if re.search(SURPRISE, t): s += 1.5; why.append("surprise")
    return s, why


ROOT = Path(__file__).resolve().parents[1]
HIST = ROOT / ".runs" / "trends_history.jsonl"
WIKI_BEAT = re.compile(HAZARD + r"|storm|weather|winter|blizzard|earthquake|tornado|aurora|eclipse|meteor", re.I)


def trends_history(rows):
    """Append this run's Trends terms; return terms seen in the last 36h that are no longer in the feed."""
    HIST.parent.mkdir(exist_ok=True)
    now_terms = {i["title"] for r in rows for i in [r] if "Trends US" in r["srcs"]}
    with open(HIST, "a") as f:
        for t in now_terms: f.write(json.dumps({"t": NOW.isoformat(), "term": t}) + "\n")
    cut = NOW - dt.timedelta(hours=36); seen = {}
    for line in HIST.read_text().splitlines():
        try: d = json.loads(line)
        except Exception: continue
        if dt.datetime.fromisoformat(d["t"]) >= cut: seen[d["term"]] = d["t"]
    return sorted((t for t in seen if t not in now_terms), key=lambda t: seen[t], reverse=True)


def wiki_top():
    """Wikipedia's most-viewed English articles yesterday that look like weather/disaster/sky topics."""
    day = NOW - dt.timedelta(days=1)
    try:
        d = json.loads(get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{day:%Y/%m/%d}"))
    except Exception as e:
        return [], f"error:{str(e)[:40]}"
    arts = d["items"][0]["articles"][:400]
    media = re.compile(r"\((film|band|TV series|album|song|actress|actor|novel|video game|singer)\)|^(Brittany|Hailee|Jon|Lee) ", re.I)
    return [(a["article"].replace("_", " "), a["views"]) for a in arts
            if re.search(r"\b(" + WIKI_BEAT.pattern + r")", a["article"].replace("_", " "), re.I)
            and not media.search(a["article"].replace("_", " "))][:15], "ok"


def faq(term):
    """Google autocomplete questions people type about a term (answer them in the story)."""
    out = []
    for pre in ("", "will ", "when ", "how much ", "can i see ", "why ", "where "):
        try:
            q = urllib.parse.quote(pre + term)
            out += json.loads(get(f"https://suggestqueries.google.com/complete/search?client=firefox&q={q}"))[1]
        except Exception: pass
    return list(dict.fromkeys(out))[:25]


def main():
    if sys.argv[1:2] == ["--faq"]:
        print("\n".join(faq(sys.argv[2]))); return
    ap = argparse.ArgumentParser(); ap.add_argument("W"); ap.add_argument("--hours", type=float, default=6); ap.add_argument("--top", type=int, default=50)
    a = ap.parse_args(); W = Path(a.W); W.mkdir(parents=True, exist_ok=True); t0 = time.time()
    with ThreadPoolExecutor(10) as ex:
        res = list(ex.map(lambda kv: feed(kv[0], kv[1], a.hours), FEEDS.items()))
    items = [i for _, its, _ in res for i in its]; health = {n: h for n, _, h in res}
    clusters = []
    for it in items:
        tk = toks(it["title"]); placed = False
        for c in clusters:
            if len(tk & c["tok"]) >= max(3, int(0.5 * min(len(tk), len(c["tok"])))):
                c["items"].append(it); c["tok"] |= tk; placed = True; break
        if not placed: clusters.append(dict(tok=set(tk), items=[it]))
    news = json.loads((Path(__file__).resolve().parents[1] / "src" / "data" / "news.json").read_text())
    cut = (NOW - dt.timedelta(days=30)).date().isoformat()
    covered = [(d["slug"], toks(" ".join([d.get("title", ""), d.get("excerpt", ""), *d.get("keyTakeaways", []), d["slug"].replace("-", " ")])))
               for d in news if (d.get("updatedAt") or d.get("publishedAt") or "")[:10] >= cut]
    DF = collections.Counter(w for _, ct in covered for w in ct)
    rows = []
    for c in clusters:
        best = max(c["items"], key=lambda i: score(i["title"])[0])
        s, why = score(best["title"]); srcs = sorted({i["src"] for i in c["items"]})
        s += min(len(srcs) - 1, 5) * 1.0
        if any(i.get("traffic") for i in c["items"]): s += 1.5; why.append("trends")
        if "hazard" not in why and not any(i.get("traffic") for i in c["items"]): s -= 2  # off-beat
        tk = toks(best["title"])
        wt = lambda ws: sum(1 / (1 + DF[w]) ** 0.5 for w in ws)
        m = max(((wt(tk & ct) / max(wt(tk), 1e-9), sl) for sl, ct in covered if tk & ct), default=(0, ""))
        # place + hazard overlap is a strong "we have this" signal even when wording differs
        m = (max(m[0], 0.45), m[1]) if m[1] and len(tk & next(ct for sl, ct in covered if sl == m[1])) >= 3 and m[0] >= 0.3 else m
        cov = "COVERED" if m[0] >= 0.55 else "maybe" if m[0] >= 0.35 else "new"
        rows.append(dict(score=round(s, 1), why=why, n_src=len(srcs), srcs=srcs, title=best["title"], url=best["url"],
                         age_h=best["age_h"], cov=cov, match=m[1] if m[0] >= 0.35 else "",
                         also=[i["title"] for i in c["items"] if i is not best][:3]))
    rows.sort(key=lambda r: (r["cov"] == "COVERED", -r["score"]))
    out = dict(generated=NOW.isoformat(), hours=a.hours, n_items=len(items), clusters=rows, health=health, runtime_s=round(time.time() - t0, 1))
    (W / "hits_scan.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"== hits: {len(items)} items -> {len(rows)} stories (top {a.top}, uncovered first)")
    for r in rows[: a.top]:
        print(f"  {r['score']:4} [{r['cov']:7}] x{r['n_src']} {','.join(r['why'])[:30]:30} | {r['title'][:110]}" + (f"  -> {r['match'][:50]}" if r["match"] else ""))
    earlier = trends_history(rows)
    if earlier: print("== earlier (Trends terms from the last 36h no longer in the feed): " + "; ".join(earlier[:15]))
    wk, wh = wiki_top(); health["Wikipedia top"] = wh if wh != "ok" else f"ok {len(wk)}"
    if wk: print("== wikipedia most-viewed (yesterday, beat-matching): " + "; ".join(f"{t} {v:,}" for t, v in wk))
    ok = [n for n, h in health.items() if h.startswith("ok")]; bad = [f"{n} ({h})" for n, h in health.items() if not h.startswith("ok")]
    print(f"== health: {len(ok)} ok, {len(bad)} empty/error, {out['runtime_s']}s" + (f" | {'; '.join(bad)}" if bad else ""))


if __name__ == "__main__":
    main()

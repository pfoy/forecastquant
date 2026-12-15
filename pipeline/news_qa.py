#!/usr/bin/env python3
"""QA gate for ForecastQuant news (src/data/news.json).

  python3 pipeline/news_qa.py                 # check every story; exit 1 if any FAIL
  python3 pipeline/news_qa.py <slug> [...]    # check these stories and also print advisory NOTEs
  add --warn-only to never exit 1

Checks: required keys, unique slug, category is one of the fixed desks (src/data/desks.ts), title length,
takeaways, body length, zero em dashes, banned hype words, https sources, cover file exists and is not reused
by another story, and every exhibit (figure / embed / chart / table / quote / agenda) is well formed.
NOTEs (advisory, never fail): a story that obviously calls for a visual but has none, sources that are only a
homepage, a cover without a credit.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEWS = os.path.join(ROOT, 'src', 'data', 'news.json')
DESKS = re.findall(r"title: '([^']+)'", open(os.path.join(ROOT, 'src', 'data', 'desks.ts')).read())
KEYS = ['slug', 'title', 'category', 'publishedAt', 'readTime', 'author', 'image', 'imageAlt', 'excerpt',
        'keyTakeaways', 'body', 'sources']
BANNED = ['massive', 'stunning', 'blockbuster', 'shocking', 'jaw-dropping', 'bombshell', 'skyrocket', 'plummet',
          'game-changer', 'game changer', 'in conclusion', 'delve', 'landscape', 'it is important to note',
          'buckle up', 'revolutionary', 'titans', 'monster storm', 'snowmageddon', 'snowpocalypse',
          'apocalyptic', 'epic', 'what to know']
NOW = datetime.now(timezone.utc)
STRICT = '--strict-times' in sys.argv
EXHIBIT_KINDS = ('figure', 'embed', 'chart', 'table', 'quote', 'agenda')


def public(path: str) -> str:
    return os.path.join(ROOT, 'public', path.lstrip('/'))


def text_of(a: dict) -> str:
    parts = [a['title'], a.get('excerpt', ''), *a.get('keyTakeaways', []), *a.get('body', [])]
    for ex in a.get('exhibits', []):
        parts += [json.dumps({k: v for k, v in ex.items() if k != 'after'}, ensure_ascii=False)]
    return ' '.join(parts)


def check_exhibit(ex: dict, nbody: int) -> list[str]:
    errs = []
    if not isinstance(ex.get('after'), int) or not -1 <= ex['after'] < nbody:
        errs.append(f"exhibit 'after' must be -1..{nbody - 1}")
    kinds = [k for k in EXHIBIT_KINDS if ex.get(k)]
    if not kinds:
        errs.append('exhibit has no figure/embed/chart/table/quote/agenda')
    fg = ex.get('figure')
    if fg:
        if fg.get('fetch') and not fg.get('src'):
            errs.append('figure not fetched yet (run python3 pipeline/news_figures.py)')
        elif not fg.get('src') or not os.path.exists(public(fg['src'])):
            errs.append(f"figure file missing {fg.get('src')}")
        if not (fg.get('alt') and fg.get('source') and str(fg.get('sourceUrl', '')).startswith('https://')):
            errs.append('figure needs alt, source and an https sourceUrl')
    em = ex.get('embed')
    if em:
        ok = (em.get('type') == 'x' and re.match(r'^https://(x|twitter)\.com/[^/]+/status/\d+', em.get('url', ''))) or \
             (em.get('type') == 'youtube' and re.search(r'(youtu\.be/|v=|embed/|shorts/|live/)[A-Za-z0-9_-]{11}', em.get('url', '')))
        if not ok:
            errs.append('embed needs type x|youtube and a status/video URL')
    c = ex.get('chart')
    if c:
        if c.get('type') not in ('bar', 'line', 'hbar') or not c.get('footnote'):
            errs.append('chart needs type bar|line|hbar and a footnote saying what was counted and where from')
        if not c.get('series') or len(c['series']) > 4:
            errs.append('chart needs 1-4 series')
        for ser in c.get('series', []):
            if len(ser.get('data', [])) != len(c.get('categories', [])):
                errs.append(f"chart series {ser.get('name')} length != categories")
    t = ex.get('table')
    if t:
        if len(t.get('headers', [])) > 5:
            errs.append('table over 5 columns')
        if not t.get('rows') or any(len(r) != len(t.get('headers', [])) for r in t['rows']):
            errs.append('table rows missing or row width != headers')
    q = ex.get('quote')
    if q and not (q.get('text') and q.get('attribution')):
        errs.append('quote needs text and attribution')
    return errs


def check(a: dict, cover_count: Counter) -> list[str]:
    errs = [f'missing key {k}' for k in KEYS if k not in a]
    if errs:
        return errs
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', a['slug']):
        errs.append('slug must be lowercase-hyphenated')
    if a['category'] not in DESKS:
        errs.append(f"category {a['category']!r} is not a desk: {DESKS}")
    if not 40 <= len(a['title']) <= 105:
        errs.append(f"title length {len(a['title'])} (aim 55-80)")
    if re.match(r'^[^:]{1,40}: ', a['title']):
        errs.append('colon headline ("Tag: what happened"): write a plain sentence (who did what, with the number)')
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'’]+", a['title'])[1:] if len(w) >= 4]
    if words and sum(w[0].isupper() for w in words) / len(words) > 0.6:
        errs.append('Title Case headline: use sentence case (MLQ style), capitals only for the first word and proper nouns')
    if re.search(r',? (Reuters|Bloomberg|AP|CNN|Fox Weather|AccuWeather|Weather Channel) (reports|says)$', a['title']):
        errs.append('title ends with ", <outlet> reports": state the news as our own headline')
    if not 2 <= len(a['keyTakeaways']) <= 5:
        errs.append(f"{len(a['keyTakeaways'])} takeaways (want 3)")
    times = {}
    for k in ('publishedAt', 'updatedAt'):
        v = a.get(k)
        if v is None or (v == 'PENDING' and not STRICT):
            continue
        try:
            times[k] = datetime.fromisoformat(v.replace('Z', '+00:00'))
        except Exception:  # noqa: BLE001
            errs.append(f'{k} not ISO ({v}): run python3 pipeline/stamp_live.py right before build')
            continue
        if times[k] > NOW + timedelta(minutes=5):
            errs.append(f'{k} {v} is in the future: times are stamped by stamp_live.py, never typed by writers')
    if 'publishedAt' in times and 'updatedAt' in times and times['updatedAt'] < times['publishedAt']:
        errs.append('updatedAt is before publishedAt')
    words = len(' '.join(a['body']).split())
    if words < 150:
        errs.append(f'body {words} words (min 150)')
    text = text_of(a)
    if '—' in text or '—' in json.dumps(a['sources'], ensure_ascii=False):
        errs.append('em dash present')
    if re.search(r'<(?!\s)[a-zA-Z/][^>]*>', text):
        errs.append('raw HTML in text')
    low = text.lower()
    errs += [f'banned phrase "{w}"' for w in BANNED if re.search(rf'\b{re.escape(w)}\b', low)]
    if not a['sources']:
        errs.append('no sources')
    for i, s in enumerate(a['sources'], 1):
        if not s.get('label') or not str(s.get('url', '')).startswith('https://'):
            errs.append(f'source {i} needs label and https url')
        elif 'news.google.com' in s['url']:
            errs.append(f'source {i} is a Google News redirect: cite the publisher URL')
    if not os.path.exists(public(a['image'])):
        if a.get('imagePrompt') and not STRICT:
            pass  # desk makes the Gemini cover in AUTORUN step 4b; notes() flags it, --strict-times fails it
        else:
            errs.append(f"cover file missing {a['image']}")
    if cover_count[a['image']] > 1:
        errs.append(f"cover {a['image']} is used by {cover_count[a['image']]} stories")
    if not a.get('imageAlt') or len(a['imageAlt']) < 20:
        errs.append('imageAlt missing or too short')
    for ex in a.get('exhibits', []):
        errs += check_exhibit(ex, len(a['body']))
    return errs


def notes(a: dict) -> list[str]:
    out = []
    exs = a.get('exhibits', [])
    has = lambda k: any(e.get(k) for e in exs)  # noqa: E731
    blob = (a['title'] + ' ' + ' '.join(a['body']) + ' ' + json.dumps(a['sources'])).lower()
    if re.search(r'(x|twitter)\.com/[^/]+/status/', blob) and not has('embed'):
        out.append('cites an X post but does not embed it')
    title = a['title'].lower()
    visual = has('embed') or has('figure') or has('chart') or has('table')
    if re.search(r'\b(hurricane|tropical storm|typhoon|cyclone)\b', title) and not visual:
        out.append('tropical cyclone story with no visual: NHC cone/advisory graphic or a GOES/NASA satellite still '
                   '(figure with "fetch"), or a track/intensity table from the NHC advisories')
    if re.search(r'\b(tornado|severe storm|derecho|hail|outlook)\b', title) and not visual:
        out.append('severe-weather story with no visual: SPC outlook map or storm-report table (spc.noaa.gov), or '
                   "the local NWS office's official X post")
    if re.search(r'\b(m ?\d\.\d|magnitude|earthquake|quake|tsunami)\b', title) and not visual:
        out.append('earthquake story with no visual: USGS ShakeMap/PAGER image from the event page, or a table of '
                   'the mainshock and largest aftershocks (time UTC, magnitude, depth)')
    if re.search(r'\b(erupt|eruption|volcano|lava|kilauea)\b', title) and not visual:
        out.append('volcano story with no visual: USGS HVO/AVO photo or webcam still (public domain), credited')
    if re.search(r'\b(aurora|northern lights|geomagnetic|g[1-5]\b|solar flare|cme|kp)\b', title) and not visual:
        out.append('space-weather story with no visual: SWPC Kp chart from our data (chart) or an SWPC/NASA SDO image')
    if re.search(r'\b(snow|blizzard|winter storm|inches|rain(fall)?|flood)\b', title) and \
            re.search(r'\d', title) and not visual:
        out.append('totals story with no visual: a table of the top official totals (NWS PNS/LSR) by place')
    if re.search(r'\b(record|warmest|coldest|hottest|wettest|driest)\b', title) and not (has('chart') or has('table')):
        out.append('record/ranking story: a chart of the series (NCEI/Copernicus values) shows the record in context')
    if re.search(r'youtube\.com/watch|youtu\.be/', blob) and not has('embed'):
        out.append('cites a YouTube video but does not embed it')
    for s in a['sources']:
        if urlparse(s.get('url', '')).path in ('', '/'):
            out.append(f"source is only a homepage, cite the exact page: {s.get('url')}")
    if a.get('imagePrompt') and not os.path.exists(public(a['image'])):
        out.append('needs its Gemini cover (desk: AUTORUN step 4b, pipeline/news_covers.py)')
    elif a['image'].startswith('/images/') and not a.get('imageCredit'):
        out.append('cover has no imageCredit (say who made it; official/PD/CC photo credit, or the Gemini credit set by news_covers.py)')
    hp = [s.get('url') for s in a['sources'] if re.search(r'api\.weather\.gov/alerts/active|summary/4\.5_week|noaa-planetary-k-index\.json', s.get('url', ''))]
    if hp and len(hp) == len(a['sources']):
        out.append('only raw data-feed sources: also cite the human-readable product page (NWS office statement, '
                   'USGS event page, SWPC alert)')
    return out


def main() -> int:
    args = [x for x in sys.argv[1:] if not x.startswith('--')]
    stories = json.load(open(NEWS))
    slugs = Counter(a.get('slug') for a in stories)
    covers = Counter(a.get('image') for a in stories)
    pick = [a for a in stories if not args or a.get('slug') in args]
    if args and len(pick) != len(set(args)):
        print('unknown slug(s):', sorted(set(args) - {a.get('slug') for a in pick}))
    bad = 0
    for a in pick:
        e = check(a, covers)
        if slugs[a.get('slug')] > 1:
            e.append('duplicate slug')
        if e:
            bad += 1
            print('FAIL', a.get('slug'), '; '.join(e))
        if args:
            for n in notes(a):
                print('NOTE', a['slug'], n)
    print(f'{len(pick) - bad}/{len(pick)} passed')
    return 0 if '--warn-only' in sys.argv or not bad else 1


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Fetch primary-source visuals for ForecastQuant news (never decorative).

Stories live in src/data/news.json (one array). In-story visuals go in a story's "exhibits" list; each entry sits
after body paragraph "after" (0-based, -1 = before the first paragraph):
  "exhibits": [{"after": 1, "figure": {"fetch": "<https image or PDF URL>", "page": 2, "alt": "...",
                "caption": "Fact-first caption.", "source": "NASA", "sourceUrl": "https://..."}}]
Running this script downloads every pending "fetch", converts it to a <=1400px JPEG at
public/images/news/fig/<slug>-<n>.jpg, sets "src" and removes "fetch". PDFs need "page" (1-indexed, pdftoppm).

Usage:
  python3 pipeline/news_figures.py                         # process pending figure specs in every story
  python3 pipeline/news_figures.py --nasa-search "artemis sls pad 39b" [--n 12]
        # list NASA Image and Video Library hits (nasa_id, date, center, credit, title)
  python3 pipeline/news_figures.py --nasa <nasa_id> --slug <story-slug> --cover
        # make that NASA photo the story cover (public/images/<slug>.jpg, sets imageCredit/imageCreditUrl)
  python3 pipeline/news_figures.py --nasa <nasa_id> --slug <story-slug> --after N [--caption "..."]
        # add it as an in-story figure after body paragraph N
  python3 pipeline/news_figures.py --nasa <nasa_id> --guide <guide-slug> --cover   # same, for a guide cover

NASA imagery is generally not copyrighted (https://www.nasa.gov/nasa-brand-center/images-and-media/), but the
library also hosts partner photos (SpaceX, Boeing, ESA, Roscosmos...). The script refuses an image whose credit
names a non-NASA organization unless you pass --allow-partner (then check that partner's terms yourself).
Only official/primary sources (NOAA/NWS/SPC/NHC/NESDIS, USGS, NASA, FEMA, agencies' own posts). Every figure
links to its source.

Weather-specific (ForecastQuant):
  python3 pipeline/news_figures.py --commons-search "tornado damage moore oklahoma" [--n 12]
        # Wikimedia Commons files with license, size and author (only CC0/PD/CC BY/CC BY-SA, >= 1200 px wide)
  python3 pipeline/news_figures.py --commons "File:Name.jpg" --slug <story-slug> --cover
        # make that Commons file the cover; checks the license via the Commons API and fills the credit
  python3 pipeline/news_figures.py --cover-url <https image URL> --slug <story-slug> --credit "NOAA/NWS Storm Prediction Center" --credit-url <page URL>
        # cover from a US government public-domain image (NOAA GOES/NESDIS, NWS, USGS, FEMA); you check the terms
For in-story figures from NOAA/USGS (SPC outlook map, NHC cone graphic, GOES satellite still, USGS ShakeMap or
PAGER image, a page of a PDF report), add a figure spec with "fetch" and run this script with no arguments.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS = ROOT / 'src' / 'data' / 'news.json'
GUIDES = ROOT / 'src' / 'data' / 'guides.json'
FIG_DIR = ROOT / 'public' / 'images' / 'news' / 'fig'
COVER_DIR = ROOT / 'public' / 'images'
UA = {'User-Agent': 'ForecastQuantNewsroom/1.0 (in-article source figures; https://forecastquant.com/about/)'}
MAX_W = 1400
NASA_API = 'https://images-api.nasa.gov'
PARTNERS = ('spacex', 'weather channel', 'accuweather', 'boeing', 'blue origin', 'esa', 'roscosmos', 'jaxa', 'lockheed', 'northrop', 'axiom',
            'rocket lab', 'united launch alliance', 'ula', 'getty', 'reuters', 'ap photo', 'aurich')


def fetch(url: str) -> tuple[bytes, str]:
    if not url.startswith('https://'):
        raise ValueError(f'not https: {url}')
    url = urllib.parse.quote(url, safe=':/?&=%~#+,;@')  # NASA asset paths can contain spaces
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90)
    return r.read(), (r.headers.get('Content-Type') or '').lower()


def to_jpeg(raw: bytes, ctype: str, url: str, page: int | None, out: Path) -> None:
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        if 'pdf' in ctype or url.lower().split('?')[0].endswith('.pdf'):
            if not page:
                raise ValueError('PDF figure needs "page"')
            (d / 'f.pdf').write_bytes(raw)
            subprocess.run(['pdftoppm', '-r', '130', '-f', str(page), '-l', str(page), '-jpeg', '-singlefile',
                            str(d / 'f.pdf'), str(d / 'p')], check=True, capture_output=True)
            src = d / 'p.jpg'
        else:
            if not (ctype.startswith('image/') or url.lower().split('?')[0].endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff'))):
                raise ValueError(f'not an image ({ctype})')
            src = d / 'img'
            src.write_bytes(raw)
        dims = subprocess.run(['sips', '-g', 'pixelWidth', str(src)], capture_output=True, text=True).stdout
        w = int(dims.strip().split()[-1])
        args = ['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '82']
        if w > MAX_W:
            args += ['--resampleWidth', str(MAX_W)]
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(args + [str(src), '--out', str(out)], check=True, capture_output=True)


import fcntl  # noqa: E402

LOCK = ROOT / 'pipeline' / '.news.lock'  # shared with pipeline/news_upsert.py so parallel agents never clobber
_lockf = None


def load(path: Path) -> list:
    global _lockf
    if _lockf is None:  # held until the process exits, so load..save is one atomic edit
        _lockf = open(LOCK, 'w')
        fcntl.flock(_lockf, fcntl.LOCK_EX)
    return json.loads(path.read_text())


def save(path: Path, data: list) -> None:
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    tmp.replace(path)


def process_all() -> int:
    stories = load(NEWS)
    changed = 0
    for a in stories:
        n = 0
        for ex in a.get('exhibits', []):
            fg = ex.get('figure')
            if not fg:
                continue
            n += 1
            if not fg.get('fetch') or fg.get('src'):
                continue
            out = FIG_DIR / f"{a['slug']}-{n}.jpg"
            k = n
            while out.exists():  # never overwrite an existing figure file
                k += 1
                out = FIG_DIR / f"{a['slug']}-{k}.jpg"
            try:
                raw, ctype = fetch(fg['fetch'])
                to_jpeg(raw, ctype, fg['fetch'], fg.get('page'), out)
            except Exception as e:  # never block a publish: report and leave the spec for a human
                print(f"FAIL {a['slug']} figure {n}: {e}")
                continue
            fg['src'] = f'/images/news/fig/{out.name}'
            fg.pop('fetch', None)
            fg.pop('page', None)
            changed += 1
            print(f"ok {a['slug']} figure {n} -> {fg['src']}")
    if changed:
        save(NEWS, stories)
    return changed


# ---------- NASA Image and Video Library ----------

def nasa_search(q: str, n: int = 12) -> None:
    url = f'{NASA_API}/search?' + urllib.parse.urlencode({'q': q, 'media_type': 'image'})
    items = json.loads(fetch(url)[0])['collection']['items'][:n]
    for it in items:
        m = it['data'][0]
        credit = m.get('photographer') or m.get('secondary_creator') or ''
        print(f"{m['nasa_id']:<32} {m.get('date_created', '')[:10]}  {m.get('center', ''):<5} "
              f"{credit[:28]:<28} {m.get('title', '')[:70]}")


def nasa_meta(nasa_id: str) -> dict:
    url = f'{NASA_API}/search?' + urllib.parse.urlencode({'nasa_id': nasa_id})
    items = json.loads(fetch(url)[0])['collection']['items']
    if not items:
        sys.exit(f'no NASA image {nasa_id}')
    return items[0]['data'][0]


def nasa_image_url(nasa_id: str) -> str:
    hrefs = [i['href'] for i in json.loads(fetch(f'{NASA_API}/asset/{urllib.parse.quote(nasa_id)}')[0])['collection']['items']]
    for suffix in ('~large.jpg', '~orig.jpg', '~medium.jpg'):
        for h in hrefs:
            if h.lower().endswith(suffix):
                return h.replace('http://', 'https://')
    sys.exit(f'no jpg asset for {nasa_id}: {hrefs[:5]}')


def nasa_credit(m: dict, allow_partner: bool) -> str:
    who = ' / '.join(x for x in (m.get('photographer'), m.get('secondary_creator')) if x)
    if any(re.search(rf'\b{re.escape(p)}\b', who.lower()) for p in PARTNERS) and not allow_partner:
        sys.exit(f'credit "{who}" names a partner organization: not NASA public domain. '
                 'Pick another image or pass --allow-partner after checking their terms.')
    who = who.replace('NASA/', '').replace('NASA /', '').strip()
    return f'NASA/{who}' if who and who.upper() != 'NASA' else 'NASA'


def add_nasa(nasa_id: str, argv: list[str]) -> None:
    allow = '--allow-partner' in argv
    m = nasa_meta(nasa_id)
    credit = nasa_credit(m, allow)
    page = f'https://images.nasa.gov/details/{urllib.parse.quote(nasa_id)}'
    url = nasa_image_url(nasa_id)
    title = (m.get('title') or '').strip()
    is_guide = '--guide' in argv
    path = GUIDES if is_guide else NEWS
    slug = argv[argv.index('--guide' if is_guide else '--slug') + 1]
    data = load(path)
    item = next((x for x in data if x['slug'] == slug), None)
    if not item:
        sys.exit(f'no {"guide" if is_guide else "story"} {slug}')
    raw, ctype = fetch(url)
    if '--cover' in argv:
        out = COVER_DIR / f'{slug}.jpg'
        to_jpeg(raw, ctype, url, None, out)
        item['image'] = f'/images/{out.name}'
        item['imageCredit'] = credit
        item['imageCreditUrl'] = page
        print(f'cover {slug} -> {item["image"]} ({credit}: {title})')
        print('Now write a specific imageAlt describing what the photo shows.')
    else:
        if is_guide:
            sys.exit('guides take covers only (--cover)')
        after = int(argv[argv.index('--after') + 1])
        cap = argv[argv.index('--caption') + 1] if '--caption' in argv else f'{title}.'
        exs = item.setdefault('exhibits', [])
        n = sum(1 for e in exs if e.get('figure')) + 1
        out = FIG_DIR / f'{slug}-{n}.jpg'
        while out.exists():  # never overwrite an existing figure file
            n += 1
            out = FIG_DIR / f'{slug}-{n}.jpg'
        to_jpeg(raw, ctype, url, None, out)
        exs.append({'after': after, 'figure': {'src': f'/images/news/fig/{out.name}', 'alt': title,
                                                'caption': cap, 'source': credit, 'sourceUrl': page}})
        exs.sort(key=lambda e: e['after'])
        print(f'figure {slug} #{n} after paragraph {after} -> /images/news/fig/{out.name} ({credit})')
    save(path, data)


# ---------- Wikimedia Commons ----------
COMMONS = 'https://commons.wikimedia.org/w/api.php'
OK_LICENSES = ('cc0', 'public domain', 'pd', 'cc by ', 'cc by-sa', 'cc-by', 'cc-by-sa')


def commons_info(titles: str) -> list[dict]:
    q = {'action': 'query', 'format': 'json', 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata',
         'titles': titles}
    pages = json.loads(fetch(f'{COMMONS}?' + urllib.parse.urlencode(q))[0])['query']['pages'].values()
    out = []
    for pg in pages:
        ii = (pg.get('imageinfo') or [{}])[0]
        md = ii.get('extmetadata', {})
        val = lambda k: re.sub(r'<[^>]+>', '', (md.get(k) or {}).get('value', '')).strip()  # noqa: E731
        out.append({'title': pg.get('title'), 'url': ii.get('url'), 'page': ii.get('descriptionurl'),
                    'width': ii.get('width', 0), 'license': val('LicenseShortName'), 'artist': val('Artist'),
                    'date': val('DateTimeOriginal')[:10], 'desc': val('ImageDescription')[:90]})
    return out


def license_ok(lic: str) -> bool:
    low = lic.lower() + ' '
    return any(x in low for x in OK_LICENSES) and 'nc' not in low.replace('-', ' ').split() and ' nd' not in low


def commons_search(q: str, n: int = 12) -> None:
    sq = {'action': 'query', 'format': 'json', 'list': 'search', 'srnamespace': 6, 'srlimit': n, 'srsearch': q}
    res = json.loads(fetch(f'{COMMONS}?' + urllib.parse.urlencode(sq))[0])
    if 'error' in res:
        sys.exit(f"Commons API error: {res['error'].get('info')} (transient: retry in a minute)")
    hits = [h['title'] for h in res['query']['search']]
    if not hits:
        print('no results')
        return
    for f in commons_info('|'.join(hits)):
        flag = 'ok ' if license_ok(f['license']) and f['width'] >= 1200 else 'NO '
        print(f"{flag} {f['width']:>5}px {f['license'][:14]:<14} {f['date']:<10} {f['artist'][:24]:<24} {f['title'][:70]}")


def set_cover(slug: str, url: str, credit: str, credit_url: str) -> None:
    data = load(NEWS)
    item = next((x for x in data if x['slug'] == slug), None)
    if not item:
        sys.exit(f'no story {slug}')
    raw, ctype = fetch(url)
    out = COVER_DIR / f'{slug}.jpg'
    to_jpeg(raw, ctype, url, None, out)
    item['image'] = f'/images/{out.name}'
    item['imageCredit'] = credit
    item['imageCreditUrl'] = credit_url
    save(NEWS, data)
    print(f'cover {slug} -> {item["image"]} ({credit})')
    print('Now write a specific imageAlt describing what the photo shows ("File photo:" if it shows an earlier event).')


def add_commons(title: str, argv: list[str]) -> None:
    f = commons_info(title if title.startswith('File:') else f'File:{title}')[0]
    if not f.get('url'):
        sys.exit(f'no Commons file {title}')
    if not license_ok(f['license']):
        sys.exit(f"license {f['license']!r} is not CC0/PD/CC BY/CC BY-SA: pick another file")
    if f['width'] < 1200:
        sys.exit(f"only {f['width']} px wide (need >= 1200)")
    who = f['artist'] or 'Wikimedia Commons'
    set_cover(argv[argv.index('--slug') + 1], f['url'], f"{who[:80]} / {f['license']} via Wikimedia Commons", f['page'])


if __name__ == '__main__':
    argv = sys.argv[1:]
    if argv[:1] == ['--nasa-search']:
        nasa_search(argv[1], int(argv[argv.index('--n') + 1]) if '--n' in argv else 12)
    elif argv[:1] == ['--nasa']:
        add_nasa(argv[1], argv)
    elif argv[:1] == ['--commons-search']:
        commons_search(argv[1], int(argv[argv.index('--n') + 1]) if '--n' in argv else 12)
    elif argv[:1] == ['--commons']:
        add_commons(argv[1], argv)
    elif argv[:1] == ['--cover-url']:
        if '--credit' not in argv or '--credit-url' not in argv:
            sys.exit('--cover-url needs --slug, --credit and --credit-url')
        set_cover(argv[argv.index('--slug') + 1], argv[1], argv[argv.index('--credit') + 1],
                  argv[argv.index('--credit-url') + 1])
    else:
        print(f'{process_all()} figure(s) fetched')

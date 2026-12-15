#!/usr/bin/env python3
"""Gemini covers for news stories (ported from RatesQuant's news_covers.py, adapted to src/data/news.json).

  python3 pipeline/news_covers.py --todo               stories that need a Gemini cover, with their prompts
  python3 pipeline/news_covers.py --prompts            same, as JSON [{slug, prompt}] for the browser session
  python3 pipeline/news_covers.py <slug> <image file>  crop one Gemini download to a 1280x720 JPEG cover
  python3 pipeline/news_covers.py --from-dir <dir>     ingest every <slug>.png/.jpg/.webp in a folder

A story needs a Gemini cover when its cover file is missing, or its cover is a generic "File photo" (imageAlt starts
with "File photo") rather than a photo of the actual event. Real photos of the event (storm, damage, eruption, satellite image of this
photo) stay. Prompt: the story's `imagePrompt`, else one built from its title.

Ingest trims the bottom/right margin (Gemini's corner watermark), takes the largest centered 16:9 region, resamples to
1280x720 JPEG (q84) with macOS `sips`, writes public/images/<slug>.jpg, and sets imageCredit/imageAlt under the
news.json lock. Look at every image before ingesting.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from news_upsert import NEWS, ROOT, locked_news  # noqa: E402

IMG = ROOT / 'public' / 'images'
CREDIT = 'AI-generated illustration (Google Gemini) for ForecastQuant'
TRIM = 0.045  # fraction trimmed off the bottom and right edges before the 16:9 crop
AVOID = 'No text, no letters, no logos, no flags or insignia, no real people, no named landmarks. Photorealistic, 16:9 landscape.'


def dims(path: Path) -> tuple[int, int]:
    out = subprocess.run(['sips', '-g', 'pixelWidth', '-g', 'pixelHeight', str(path)], capture_output=True, text=True).stdout
    return int(re.search(r'pixelWidth: (\d+)', out).group(1)), int(re.search(r'pixelHeight: (\d+)', out).group(1))


def needs_cover(s: dict) -> bool:
    img = s.get('image') or f"/images/{s['slug']}.jpg"
    if not (ROOT / 'public' / img.lstrip('/')).exists():
        return True
    if s.get('imageCredit') == CREDIT:
        return False
    return (s.get('imageAlt') or '').lower().startswith('file photo')


def prompt_for(s: dict) -> str:
    return s.get('imagePrompt') or f"Editorial news illustration for the headline \"{s['title']}\". {AVOID}"


def todo() -> list[dict]:
    return [{'slug': s['slug'], 'prompt': prompt_for(s)} for s in json.loads(NEWS.read_text()) if needs_cover(s)]


def ingest(slug: str, src: Path, alt_arg: str | None = None) -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    out = IMG / f'{slug}.jpg'
    with tempfile.TemporaryDirectory() as d:
        png = Path(d) / 'src.png'
        subprocess.run(['sips', '-s', 'format', 'png', str(src), '--out', str(png)], capture_output=True, check=True)
        w, h = dims(png)
        uw, uh = int(w * (1 - TRIM)), int(h * (1 - TRIM))
        cw = min(uw, int(uh * 16 / 9))
        ch = int(cw * 9 / 16)
        x, y = (uw - cw) // 2, (uh - ch) // 2
        crop = Path(d) / 'crop.png'
        subprocess.run(['sips', '-c', str(ch), str(cw), '--cropOffset', str(y), str(x), str(png), '--out', str(crop)],
                       capture_output=True, check=True)
        new = Path(d) / 'out.jpg'
        subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '84', '--resampleHeightWidth', '720', '1280',
                        str(crop), '--out', str(new)], capture_output=True, check=True)
        with locked_news() as data:
            hit = [s for s in data if s['slug'] == slug]
            if not hit:
                sys.exit(f'no story {slug} in news.json')
            s = hit[0]
            new.replace(out)
            s['image'] = f'/images/{slug}.jpg'
            s['imageCredit'] = CREDIT
            s.pop('imageCreditUrl', None)
            old = s.get('imageAlt') or ''
            # a "File photo" alt describes the OLD photo, never the new illustration: pass the alt (3rd arg)
            alt = alt_arg or s.get('imagePromptAlt') or ('' if old.lower().startswith('file photo') else old) or s['title']
            s['imageAlt'] = re.sub(r'^file photo:\s*', '', alt, flags=re.I)
            s['imageAlt'] = 'Illustration: ' + s['imageAlt'][0].lower() + s['imageAlt'][1:] if not s['imageAlt'].lower().startswith('illustration') else s['imageAlt']
    print(f'ok {slug}: {src.name} {w}x{h} -> 1280x720 ({out.stat().st_size // 1024} KB)')


def main() -> None:
    args = sys.argv[1:]
    if not args or args[0] == '--todo':
        rows = todo()
        for r in rows:
            print(f"{r['slug']}\n    {r['prompt']}")
        print(f'{len(rows)} stories need covers')
    elif args[0] == '--prompts':
        print(json.dumps(todo(), indent=1, ensure_ascii=False))
    elif args[0] == '--from-dir':
        d = Path(args[1]).expanduser()
        for r in todo():
            hits = [p for ext in ('png', 'jpg', 'jpeg', 'webp') for p in d.glob(f"{r['slug']}.{ext}")]
            if hits:
                ingest(r['slug'], hits[0])
    else:
        ingest(args[0], Path(args[1]).expanduser(), args[2] if len(args) > 2 else None)


if __name__ == '__main__':
    main()

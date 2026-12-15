#!/usr/bin/env python3
"""Safely add or change stories in src/data/news.json while other agents work in parallel.

  python3 pipeline/news_upsert.py story.json          # one object or a list of objects
  python3 pipeline/news_upsert.py --delete-key <slug> <key>   # remove one field from a story

Each object needs "slug". A slug not in news.json is inserted as a new story (it must be complete).
A slug already there is patched: every key in the object replaces that key in the live story; other keys stay.
Every change runs under an exclusive lock (pipeline/.news.lock), which pipeline/news_figures.py also takes, so
parallel writers never overwrite each other. Stories are kept newest first by publishedAt.
Never hand-edit news.json while other agents are running; use this.

Times (owner 2026-12-14: never backdate, never future-date): writers never set publishedAt/updatedAt. A new story
gets publishedAt "PENDING"; a patch that changes content (anything but title/readTime/image fields) gets updatedAt
"PENDING". `python3 pipeline/stamp_live.py` replaces PENDING with the real time right before build + deploy, so the
site shows when the story actually went live. Writer-supplied times are ignored unless --keep-times (corrections).
"""
from __future__ import annotations

import fcntl
import json
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEWS = ROOT / 'src' / 'data' / 'news.json'
LOCK = ROOT / 'pipeline' / '.news.lock'


@contextmanager
def locked_news(path: Path = NEWS):
    """Yield the parsed list under an exclusive lock; it is saved on clean exit."""
    with open(LOCK, 'w') as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        data = json.loads(path.read_text())
        yield data
        data.sort(key=lambda s: s.get('publishedAt', ''), reverse=True)
        tmp = path.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
        tmp.replace(path)


COSMETIC = {'imagePrompt', 'slug', 'title', 'readTime', 'image', 'imageAlt', 'imageCredit', 'imageCreditUrl', 'publishedAt',
            'updatedAt'}


def main(argv: list[str]) -> None:
    keep = '--keep-times' in argv
    argv = [a for a in argv if a != '--keep-times']
    if argv[:1] == ['--delete-key']:
        slug, key = argv[1], argv[2]
        with locked_news() as data:
            s = next(x for x in data if x['slug'] == slug)
            s.pop(key, None)
        print(f'removed {key} from {slug}')
        return
    objs = json.loads(Path(argv[0]).read_text())
    objs = objs if isinstance(objs, list) else [objs]
    with locked_news() as data:
        by = {s['slug']: s for s in data}
        for o in objs:
            if not keep:
                o.pop('publishedAt', None)
                o.pop('updatedAt', None)
            if o.get('imagePrompt') and not o.get('image') and not by.get(o['slug'], {}).get('image'):
                o['image'] = f"/images/{o['slug']}.jpg"  # Gemini cover made by the desk (AUTORUN 4b)
            if o['slug'] in by:
                cur = by[o['slug']]
                if not keep and cur.get('publishedAt') != 'PENDING' and any(k not in COSMETIC and cur.get(k) != v for k, v in o.items()):
                    o['updatedAt'] = 'PENDING'
                by[o['slug']].update(o)
                print(f"patched {o['slug']}: {', '.join(k for k in o if k != 'slug')}")
            else:
                if not keep:
                    o['publishedAt'] = 'PENDING'
                data.append(o)
                print(f"inserted {o['slug']}")


if __name__ == '__main__':
    if not sys.argv[1:]:
        sys.exit(__doc__)
    main(sys.argv[1:])

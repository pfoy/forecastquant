#!/usr/bin/env python3
"""Safely add or change stories in src/data/news.json while other agents work in parallel.

  python3 pipeline/news_upsert.py story.json          # one object or a list of objects
  python3 pipeline/news_upsert.py --delete-key <slug> <key>   # remove one field from a story

Each object needs "slug". A slug not in news.json is inserted as a new story (it must be complete).
A slug already there is patched: every key in the object replaces that key in the live story; other keys stay.
Every change runs under an exclusive lock (pipeline/.news.lock), which pipeline/news_figures.py also takes, so
parallel writers never overwrite each other. Stories are kept newest first by publishedAt.
Never hand-edit news.json while other agents are running; use this.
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


def main(argv: list[str]) -> None:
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
            if o['slug'] in by:
                by[o['slug']].update(o)
                print(f"patched {o['slug']}: {', '.join(k for k in o if k != 'slug')}")
            else:
                data.append(o)
                print(f"inserted {o['slug']}")


if __name__ == '__main__':
    if not sys.argv[1:]:
        sys.exit(__doc__)
    main(sys.argv[1:])

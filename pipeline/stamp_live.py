#!/usr/bin/env python3
"""Stamp real publish/update times right before build + deploy (owner 2026-12-14: never backdate, never future-date).

  python3 pipeline/stamp_live.py      # every publishedAt/updatedAt == "PENDING" becomes now (UTC, to the minute)
  python3 pipeline/stamp_live.py <slug> ...   # only these slugs (use this while a second publisher shares news.json)

Run it as the last step before `npm run build` and the deploy, so the times match when the story went live.
"""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from news_upsert import locked_news  # noqa: E402

only = set(sys.argv[1:])
now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:00Z')
n = 0
with locked_news() as data:
    for s in data:
        if only and s['slug'] not in only:
            continue
        for k in ('publishedAt', 'updatedAt'):
            if s.get(k) == 'PENDING':
                s[k] = now
                n += 1
                print(f'{k} {now} {s["slug"]}')
print(f'{n} time(s) stamped')

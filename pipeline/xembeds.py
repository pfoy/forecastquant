#!/usr/bin/env python3
"""Official-post sweep on X for embeds (owner approved 2026-12-17: "yes!" to using MLQ.ai's X API token).

One X API v2 recent-search call per run (<= 100 post reads): recent ORIGINAL posts (no retweets/replies) from
official weather/hazard accounts, written to <W>/xposts.txt for the desk and writers to pick embeds from.

Posts here are EMBED CANDIDATES from the official account itself (NWS, NOAA, NHC, SPC, WPC, CPC, SWPC, USGS and
the NWS office accounts you pass). Embed one only when it carries the story's key update or graphic, as
`"embed": {"type": "x", "url": "https://x.com/<account>/status/<id>", "caption": "..."}`. Facts in the story still
come from the primary product (alert, discussion, LSR, event page); the post is the visual, not the citation.
Never embed reposts, fan or aggregator accounts.

Usage: python3 pipeline/xembeds.py <W> [--hours 6] [--offices NWSSpokane,NWSCheyenne] [--only-offices]
Token: X_BEARER_TOKEN in ~/code/blockdecode/.env (shared with MLQ.ai; never printed). Exit 2 on 401/402/429
(402 = out of credits: owner tops up at developer.x.com billing) so the slot report flags it.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENV = Path.home() / "code/blockdecode/.env"
CORE = ["NWS", "NWSSPC", "NWSWPC", "NHC_Atlantic", "NHC_Pacific", "NWSCPC", "NOAA", "NWSSWPC", "USGS_Quakes",
        "USGSVolcanoes", "NOAASatellites", "NWSNHC"]
MAXQ = 512  # recent-search query length limit (basic tier)


def token():
    for line in ENV.read_text().splitlines():
        if line.startswith("X_BEARER_TOKEN="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def build_query(accts):
    tail = ") -is:retweet -is:reply"
    q, used = "(", []
    for a in accts:
        part = ("" if not used else " OR ") + f"from:{a}"
        if len(q) + len(part) + len(tail) > MAXQ:
            break
        q += part
        used.append(a)
    return q + tail, used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("W")
    ap.add_argument("--hours", type=float, default=6)
    ap.add_argument("--offices", default="", help="comma list of NWS office handles, e.g. NWSSpokane,NWSCheyenne")
    ap.add_argument("--only-offices", action="store_true")
    a = ap.parse_args()
    offices = [x.strip().lstrip("@") for x in a.offices.split(",") if x.strip()]
    accts = offices + ([] if a.only_offices else CORE)
    q, used = build_query(accts)
    dropped = [x for x in accts if x not in used]
    start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - min(a.hours, 167) * 3600))
    params = {"query": q, "start_time": start, "max_results": 100,
              "tweet.fields": "created_at,public_metrics,attachments", "expansions": "author_id,attachments.media_keys",
              "media.fields": "type", "user.fields": "username"}
    tok = token()
    if not tok:
        print("X API ERROR: no X_BEARER_TOKEN in ~/code/blockdecode/.env")
        sys.exit(2)
    req = urllib.request.Request("https://api.x.com/2/tweets/search/recent?" + urllib.parse.urlencode(params),
                                 headers={"Authorization": "Bearer " + tok})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=25).read())
    except urllib.error.HTTPError as e:
        print(f"X API ERROR HTTP {e.code} (402 = out of credits: owner tops up at developer.x.com billing; "
              f"429 = rate limit; never work around)")
        sys.exit(2)
    inc = d.get("includes") or {}
    users = {u["id"]: u["username"] for u in inc.get("users", [])}
    media = {m["media_key"]: m["type"] for m in inc.get("media", [])}
    rows = []
    for t in sorted(d.get("data") or [], key=lambda x: x["created_at"], reverse=True):
        text = re.sub(r"\s+", " ", t["text"]).strip()
        u = users.get(t["author_id"], "?")
        kinds = sorted({media.get(k, "?") for k in (t.get("attachments") or {}).get("media_keys", [])})
        tag = ("[" + ",".join(kinds) + "]") if kinds else "[text]"
        rows.append(f"{t['created_at'][:16]}Z  @{u:<15} {tag:<14} {t['public_metrics']['like_count']:>5} likes  "
                    f"{text[:240]}  https://x.com/{u}/status/{t['id']}")
    out = Path(a.W) / "xposts.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# OFFICIAL X POSTS (embed candidates; facts still cite the primary product; [photo] posts usually "
                   "carry the office graphic)\n" + "\n".join(rows) + "\n")
    print(f"xembeds: {len(rows)} posts from {len(used)} accounts since {start} -> {out}"
          + (f" (dropped for query length: {','.join(dropped)})" if dropped else ""))


if __name__ == "__main__":
    main()

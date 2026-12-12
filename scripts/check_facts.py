#!/usr/bin/env python3
"""
Pre-deploy QA and fact-integrity checker for ForecastQuant.
Checks dist/ HTML for:
  1. NaN / undefined / Infinity rendering bugs
  2. Em dashes (U+2014, &mdash;, &#8212;)
  3. Broken internal links
  4. Evergreen page word counts in <main> (flags <500w stubs)
  5. Primary-source citations in src/data/facts.ts
"""

import glob
import os
import re
import sys
from collections import defaultdict
from html.parser import HTMLParser


class MainTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_main = False
        self.skip_depth = 0
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main = True
        elif self.in_main and tag in ("script", "style", "svg", "noscript"):
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag == "main":
            self.in_main = False
        elif self.in_main and tag in ("script", "style", "svg", "noscript") and self.skip_depth > 0:
            self.skip_depth -= 1

    def handle_data(self, data):
        if self.in_main and self.skip_depth == 0:
            self.chunks.append(data)


EVERGREEN_PREFIXES = ("/calculators/", "/guides/", "/states/", "/space-weather/", "/cities/")
BAD_TOKEN_RE = re.compile(r"\b(?:NaN|undefined|Infinity)\b")


def check_facts_module(path: str) -> list[str]:
    errors = []
    if not os.path.isfile(path):
        return [f"Missing primary-source facts module: {path}"]
    with open(path, "r", encoding="utf-8") as f:
        src = f.read()
    urls = re.findall(r"sourceUrl:\s*'([^']+)'", src)
    dates = re.findall(r"verifiedDate:\s*'(\d{4}-\d{2}-\d{2})'", src)
    if len(urls) < 5:
        errors.append(f"Expected >=5 primary sourceUrls in {path}, found {len(urls)}")
    if len(dates) != len(urls):
        errors.append(f"Mismatch between sourceUrl ({len(urls)}) and verifiedDate ({len(dates)}) in {path}")
    for u in urls:
        if not u.startswith("https://"):
            errors.append(f"Non-HTTPS sourceUrl in {path}: {u}")
    return errors


def main() -> int:
    strict_words = "--strict-words" in sys.argv
    dist = "dist"
    if not os.path.isdir(dist):
        print("ERROR: dist/ directory not found. Run `npm run build` first.")
        return 1

    fact_errors = check_facts_module("src/data/facts.ts")
    html_files = sorted(glob.glob(os.path.join(dist, "**", "*.html"), recursive=True))

    em_dash_hits = []
    bad_tokens = []
    broken_links = []
    evergreen_under_500 = []
    evergreen_under_600 = []
    section_counts = defaultdict(list)

    for path in html_files:
        rel = "/" + os.path.relpath(path, dist).replace("index.html", "")
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            html = f.read()

        if "\u2014" in html or "&mdash;" in html or "&#8212;" in html:
            em_dash_hits.append(rel)

        parser = MainTextExtractor()
        parser.feed(html)
        main_text = " ".join(parser.chunks)

        for m in BAD_TOKEN_RE.finditer(main_text):
            bad_tokens.append((rel, m.group(0)))

        words = len(re.findall(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*", main_text))
        parts = [p for p in rel.split("/") if p]
        sec_key = "/" + parts[0] + "/" if parts else "/"
        section_counts[sec_key].append((words, rel))

        if any(rel.startswith(pref) for pref in EVERGREEN_PREFIXES):
            if words < 500:
                evergreen_under_500.append((words, rel))
            if words < 600:
                evergreen_under_600.append((words, rel))

        for m in re.finditer(r'href="(/[^"]*)"', html):
            href = m.group(1)
            if href.startswith("//"):
                continue
            clean = href.split("#")[0].split("?")[0]
            if not clean:
                continue
            target_rel = clean.lstrip("/")
            candidates = [
                os.path.join(dist, target_rel),
                os.path.join(dist, target_rel, "index.html"),
                os.path.join(dist, target_rel.rstrip("/") + ".html"),
            ]
            if not any(os.path.isfile(c) for c in candidates):
                broken_links.append((rel, href))

    print(f"=== ForecastQuant Pre-Deploy Audit ({len(html_files)} HTML pages) ===")
    print(f"Primary-source facts errors: {len(fact_errors)}")
    for e in fact_errors:
        print(f"  FACT ERROR: {e}")
    print(f"NaN/undefined/Infinity hits: {len(bad_tokens)}")
    for b in bad_tokens[:10]:
        print(f"  BAD TOKEN: {b}")
    print(f"Em dash hits: {len(em_dash_hits)}")
    for e in em_dash_hits[:10]:
        print(f"  EM DASH: {e}")
    print(f"Broken internal links: {len(broken_links)}")
    for b in broken_links[:10]:
        print(f"  BROKEN LINK: {b}")

    print("\n--- Section Word Counts (<main>) ---")
    for k in sorted(section_counts.keys()):
        ws = [x[0] for x in section_counts[k]]
        u6 = sum(1 for x in ws if x < 600)
        print(f"  {k:22s} pages={len(ws):2d}  <600w={u6:2d}  min={min(ws):4d}  avg={sum(ws)//len(ws):4d}  max={max(ws):4d}")

    print(f"\nEvergreen pages <500w: {len(evergreen_under_500)} | <600w: {len(evergreen_under_600)}")
    for w, r in sorted(evergreen_under_500)[:15]:
        print(f"  STUB (<500w): {w:4d}w  {r}")

    hard_fail = bool(fact_errors or bad_tokens or em_dash_hits or broken_links)
    if strict_words and evergreen_under_500:
        hard_fail = True

    return 1 if hard_fail else 0


if __name__ == "__main__":
    sys.exit(main())

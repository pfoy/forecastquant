# ForecastQuant newsroom slot (adapted 2026-12-14 from DollarQuant/AerospaceQuant AUTORUN.md, MLQ-style rotation)

Each run is one slot. The cron prompt names it; if not, use the latest slot at or before now. Weather has no
weekend: the same 6 slots run every day. Times are CET (owner's clock; ET = CET-6 until March 8, 2027).

| CET   | ET    | Label        | Focus (every slot still runs the full official layer + hits desk) |
|-------|-------|--------------|------|
| 07:07 | 01:07 | Overnight    | Global quakes/tsunami/eruptions, West Pacific/Indian Ocean cyclones (JTWC), Europe storms, SWPC overnight, US evening storm reports (SPC) |
| 11:07 | 05:07 | US Dawn      | **Discover morning push**: today's US hazards (SPC 06Z Day 1, NWS warnings/watches, WPC snow), overnight totals, school/travel impacts |
| 14:07 | 08:07 | US Morning   | SPC 13Z outlook, NWS morning AFDs and PNS totals, FEMA, utility outages; climate releases due today (see carryover) |
| 17:37 | 11:37 | US Midday    | NCEI monthly reports (11:00 ET), CPC outlooks/ENSO (Thu), Copernicus, NOAA releases; SWPC; updates on morning stories |
| 21:07 | 15:07 | US Afternoon | Convection as it fires (SPC watches/MDs), NHC 4 p.m. ET advisories in season, FEMA declarations, afternoon hits |
| 01:07 | 19:07 | US Evening   | Tornado/severe events and reports, tonight's aurora/sky (SWPC evening), West Coast storms, big quakes in the Americas |

**Coverage, not a quota, but take the shots.** Triage everything new since the last slot and write every item that
clears the bar, plus 3-8 hit-shaped shots from the hits desk when signals support them (owner 2026-12-14: "too
cautious"). Zero is fine only when nothing is trending and nothing official is happening; never invent facts to fill. Quality beats volume (Google "scaled content" risk).
Rules for stories, desks and visuals: `pipeline/WRITER_BRIEF.md`; hits: `pipeline/HITS.md`.

**One Claude newsroom.** Only one Claude session runs these slots. If ListAgents shows another Claude session
holding ForecastQuant newsroom crons, message it to delete them. Another publisher has committed stories here
("news: publish N ForecastQuant stories"): never touch its files; read what it shipped (step 2) and never duplicate it.

## Story bar
A primary source (NWS product, SPC/NHC/WPC/CPC product, USGS event page or volcano notice, SWPC alert/forecast,
NCEI/Copernicus report, FEMA declaration, tsunami.gov message, a government's official toll) and at least one of:
- a hazard affecting people now or within ~72 hours, with the official forecast or warning (where, when, how much);
- an event that happened, with official numbers (totals, reports, magnitude/PAGER, Kp/G-scale, deaths, outages);
- an official record, monthly/seasonal report, outlook or ENSO change;
- a declaration, alert-level change or policy action that changes what people should do.
- a trending weather topic (hits desk) with an official forecast or explanation behind it, including big-metro
  forecast service pieces and "tonight" sky/aurora pieces.
Out of scope: forecasts nobody is searching for with nothing unusual in them, raw count round-ups ("NWS has 655
alerts") with no hazard behind them, remote-ocean M4-5 quakes with no impact, wishcasting with no official product,
foreign items with no reachable official or reputable source.

## Steps
1. **Tree.** `cd /Users/peterfoy/code/forecastquant && git status --short`; only ever stage your own files.
   `W=/Users/peterfoy/code/forecastquant/.runs/$(date +%m%d-%H%M)` (gitignored).
2. **Gather** (all required):
   - `python3 scripts/fetch_data.py` (refreshes alerts, quakes, space weather, cities). If a feed fails, keep the
     old file (`git checkout src/data/<file>.json`) and say so.
   - `python3 pipeline/desk_scan.py $W --hours <since last slot, 3-8>`: official layer + outlets + carryover. Read
     the `== health:` line; report any `error`, never work around a block.
   - `python3 pipeline/hitscan.py $W --hours <same>` and follow `pipeline/HITS.md`.
   - `tail -8 pipeline/desk_log.md` (what earlier slots did and skipped; skipped leads get a second look) and
     `git log --since="8 hours ago" --format="%h %s" -- src/data/news.json` (what any publisher shipped).
3. **Triage.** Official layer first, then hits, then outlets as demand. Pick every NEW and UPDATE that clears the
   bar (no cap; > 6 items means more writer agents). One storm = one story (plus updates), not one per city.
   Scheduled releases not out yet: one line in `pipeline/carryover.txt` (`YYYY-MM-DD HH:MM ET | event | angle`);
   never "write after release". When it lands, the next slot writes it and deletes the line.
4. **Write.** General-purpose writer agents in parallel, 1-3 items each, prompt: "Read and follow
   /Users/peterfoy/code/forecastquant/pipeline/WRITER_BRIEF.md. Today is <date>, now <time UTC>. Items: <NEW or
   UPDATE(slug), desk, primary-source URLs, hit angle + demand evidence, suggested visual, internal links>. Insert/
   patch only with `python3 pipeline/news_upsert.py <file>`. Do not build, commit or deploy. Never open Chrome
   (the desk makes Gemini covers); never work around a 403." Writers re-check news.json titles right before writing.
4b. **Gemini covers (owner 2026-12-15, same as AerospaceQuant/RatesQuant).** `python3 pipeline/news_covers.py --todo`
   lists stories with no cover or only a generic "File photo" one; do the NEW/UPDATED stories of this slot (plus up
   to 3 older ones from the list per slot until it is empty). Load the Chrome tools (one ToolSearch), open a NEW tab
   at gemini.google.com and check the signed-in account (`[aria-label*="Google Account"]`): peter.foy5 Google
   account first, peter@mlq.ai as backup, **never a dealroom.co account** (if only that is signed in, stop and ask in
   chat). One prompt per image, "Generate an image: <imagePrompt>" (landscape 16:9). Reject any result with text,
   logos, garbled insignia or a person as the focus; regenerate once with a tighter prompt. Method that works here (2026-12-15): in the
   chat, fill the `[contenteditable="true"]` box via `document.execCommand('insertText', ...)`, click
   `button[aria-label="Send message"]`, poll until one more `img` with naturalWidth > 500 exists (~30-60 s; 2720x1530),
   then capture it WITHOUT ~/Downloads (shared with the sister desks; a download race lost
   a cover and mixed files on 2026-12-15): overlay the last big `img` full-viewport (fixed div, black, img
   `width:100vw;height:auto;max-height:100vh;object-fit:contain`), hover the mouse into the black letterbox, compute
   the image rect (16:9 inside the viewport), `computer zoom` that rect with `save_to_disk: true` at FULL scale
   (~1456x819), LOOK at it, then `python3 pipeline/news_covers.py <slug> <saved png> "Illustration: <what the image shows>"` (always pass the alt: an old "File photo" alt describes the old photo). Never move or delete files in
   ~/Downloads. Close the tab when done. Real images of the actual event stay; don't replace them.
5. **Review + QA.** Remove anything a writer flags unverified; fix premises they flag wrong. Read every new story
   once; re-check own math. `python3 pipeline/news_figures.py` then `python3 pipeline/news_qa.py <every new/updated
   slug>`: no FAIL; act on every NOTE (visual, homepage source) unless there is a stated reason.
6. **Stamp + build.** Right before building, `python3 pipeline/stamp_live.py` (PENDING publishedAt/updatedAt become
   now; never type times by hand, never backdate, never future-date), then
   `python3 pipeline/news_qa.py --strict-times && npm run build && python3 scripts/check_facts.py`. Go straight on to
   commit and deploy so the stamped time is when the story went live.
7. **Commit.** Stage only `src/data/news.json`, the refreshed data files you meant to ship, `public/images/<slug>.jpg`,
   `public/images/news/fig/*` and pipeline files you changed. Message `newsroom: <label> <YYYY-MM-DD HH:MM> CET (N new,
   M updated)` + `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Prefix with
   `GIT_AUTHOR_NAME="Peter Foy" GIT_AUTHOR_EMAIL="peterfoy@Peters-MacBook-Pro.local" GIT_COMMITTER_NAME="Peter Foy" GIT_COMMITTER_EMAIL="peterfoy@Peters-MacBook-Pro.local"`. Never push.
8. **Deploy.** `npx wrangler pages deploy dist --project-name forecastquant --branch main --commit-dirty=true`, then
   `curl -s -o /dev/null -w '%{http_code}' https://forecastquant.com/news/<slug>/` for each new/updated story: all 200.
9. **Log.** Append to `pipeline/desk_log.md`:
   `- YYYY-MM-DD HH:MM CET <label> | published N: <slugs> | updated M: <slugs> | hits: <picks> | skipped: <reasons> | health: <line>`.
10. **Report** in short plain words: slot, stories (headline, desk, visual), updates, hits picks, dropped and why, health.
11. **Top up the schedule.** CronList. Every slot in the next 24 hours must have a one-shot cron (`recurring: false`)
    with prompt `ForecastQuant newsroom slot <HH:MM CET> <label>: read
    /Users/peterfoy/code/forecastquant/pipeline/AUTORUN.md and follow it exactly.` Create missing ones. No recurring
    crons. Questions for the owner go in plain chat text, never a pop-up dialog (it blocks scheduled jobs).

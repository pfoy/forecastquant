# ForecastQuant newsroom slot (adapted 2026-12-14 from DollarQuant/AerospaceQuant AUTORUN.md, MLQ-style rotation)

Each run is one slot of the desk rotation in `pipeline/desks/rotation.json` (MLQ-style hourly rotation since
2026-12-15, same shape as CrudeQuant/PolicyQuant). The cron prompt names the slot (time, label, desks). If it does
not: Mon-Fri the latest `weekday_slots` time at or before now, Sat/Sun the latest `weekend_slots` time. Times are CET
(ET = CET-6 until March 8, 2027). **FULL** slots (07:07, 11:07, 14:07, 17:37, 21:07, 01:07) sweep every desk, do
backlog covers and refresh carryover; **pair** slots sweep their two desks' official sources plus the whole hits desk
(hits are always in) and only do covers for their own new stories. Each slot's `why` in rotation.json says what
usually lands then. Pair slots are short: a quiet pair slot with 0-2 stories is fine; FULL slots aim for 4-8.
**HITS** slots (label `HITS`, MLQ.ai hits desk style since 2026-12-16; weekdays 11:52, 14:52, 18:37, 20:17,
22:12, 00:07, 02:07; weekends 11:22, 15:22, 19:52, 22:52, 02:22) are dedicated Hits Desk runs: follow
`pipeline/HITS.md` "Hits desk slots" (signals first, any desk, 4-8 hit-shaped NEW, own log `pipeline/hits_log.md`)
instead of steps 2-4 below; steps 1 and 4b-11 are the same.

**Volume, MLQ rotation style (owner 2026-12-15: "too cautious ... the other desks have a bit more volume").**
Target **25-40 NEW stories a day** across the rotation (sister desks: 15-45), 4-8 per FULL slot, plus updates. Triage everything new since
the last slot, write every item that clears the bar, and take 3-8 hit-shaped shots from the hits desk. Fewer than 4
NEW in a FULL slot needs a reason in the desk log (genuinely quiet news day). Never invent facts to fill; every number sourced.
Rules for stories, desks and visuals: `pipeline/WRITER_BRIEF.md`; hits: `pipeline/HITS.md`.

**Second publisher (owner 2026-12-21: "both should stay, there is a different model running, you lead").** Another
model publishes here every 3 hours at about :09 CET (00:09, 03:09 ... 21:09; commits "news: publish N ForecastQuant
stories"). This rotation leads; never touch its stories or files, read what it shipped before triage (step 2 git log)
and never duplicate it. Stamp ONLY this slot's slugs (`stamp_live.py <slugs>`), QA only your slugs, and don't start a
build/deploy between :05 and :20 of hours 0,3,6,9,12,15,18,21 CET (wait it out). Its uncommitted working-tree changes
(e.g. src/pages, src/components) are not yours: never stage them.

**One Claude newsroom.** Only one Claude session runs these slots. If ListAgents shows another Claude session
holding ForecastQuant newsroom crons, message it to delete them. Another publisher has committed stories here
("news: publish N ForecastQuant stories"): never touch its files; read what it shipped (step 2) and never duplicate it.

## Story bar (loosened 2026-12-15 to the sister desks' bar)
A primary source (NWS product, SPC/NHC/WPC/CPC product, USGS event page or volcano notice, SWPC alert/forecast,
NCEI/Copernicus report, FEMA declaration, tsunami.gov message, a government's official toll, a utility outage map,
a DOT/airport/school-district notice) **or two reputable outlets that agree** (attribute by name: "according to
AP and Reuters"), and at least one of:
- a hazard affecting people now or within ~72 hours, with the forecast or warning (where, when, how much);
- an event that happened, with numbers (totals, reports, magnitude, Kp/G-scale, deaths, outages, flights cancelled);
- a record, monthly/seasonal report, outlook or ENSO change;
- a declaration, alert-level change, closure or policy action that changes what people should do;
- a trending weather/space topic (hits desk) with a forecast or explanation behind it: big-metro forecast service
  pieces, "tonight" sky/aurora/meteor pieces, viral weather video or photo explained, weather at a big game/event;
- global disasters with reputable reporting: any quake M5.5+ near people or M6.5+ anywhere, deadly floods, cyclones,
  volcano eruptions, heat/cold deaths, wildfires, worldwide (not only the US).
**One storm, several angles.** A big storm gets separate stories when each angle has its own searchers and its own
numbers: snow totals, travel (flights/roads), power outages, school closures, a city's first snow/record, the next
system. Updates to the main story still happen; don't fold every angle into one long page.
"Not reachable on a primary source" is not by itself a reason to skip: two reputable outlets that agree clear the
bar (say who reported it). Out of scope: forecasts nobody is searching for with nothing unusual in them, raw count
round-ups ("NWS has 655 alerts"), remote-ocean M4-5 quakes, wishcasting with no forecast behind it, single-source
rumors, opinion.

## Steps
1. **Tree.** `cd /Users/peterfoy/code/forecastquant && git status --short`; only ever stage your own files.
   `W=/Users/peterfoy/code/forecastquant/.runs/$(date +%m%d-%H%M)` (gitignored).
2. **Gather** (all required):
   - `python3 scripts/fetch_data.py` (refreshes alerts, quakes, space weather, cities). If a feed fails, keep the
     old file (`git checkout src/data/<file>.json`) and say so.
   - `python3 pipeline/desk_scan.py $W --hours <since last slot + 1, 2-8>`: official layer + outlets + carryover. Read
     the `== health:` line; report any `error`, never work around a block.
   - `python3 pipeline/hitscan.py $W --hours <same>` and follow `pipeline/HITS.md`.
   - `python3 pipeline/xembeds.py $W --hours <since last slot + 2> --offices <NWS office handles for today's stories,
     e.g. NWSSpokane,NWSCheyenne>` (owner approved 2026-12-17; one X API call, MLQ.ai token): official posts in
     `$W/xposts.txt`. Leads (an SPC/WPC/office post can flag a new product) and embed candidates; pass the matching
     post URL to the writer. Exit 2 = 401/402/429: report it, never work around.
   - `tail -8 pipeline/desk_log.md` (what earlier slots did and skipped; skipped leads get a second look) and
     `git log --since="8 hours ago" --format="%h %s" -- src/data/news.json` (what any publisher shipped).
3. **Triage.** Official layer first, then hits, then outlets as demand. Pick every NEW and UPDATE that clears the
   bar (no cap; aim 4-8 NEW; > 6 items means more writer agents, 1-2 items each). Big storms: one story per angle
   with its own searchers (see "One storm, several angles"); never two pages on the same angle.
   Scheduled releases not out yet: one line in `pipeline/carryover.txt` (`YYYY-MM-DD HH:MM ET | event | angle`);
   never "write after release". When it lands, the next slot writes it and deletes the line.
4. **Write.** General-purpose writer agents in parallel, 1-3 items each, prompt: "Read and follow
   /Users/peterfoy/code/forecastquant/pipeline/WRITER_BRIEF.md. Today is <date>, now <time UTC>. Items: <NEW or
   UPDATE(slug), desk, primary-source URLs, hit angle + demand evidence, suggested visual, internal links>. Insert/
   patch only with `python3 pipeline/news_upsert.py <file>`. Do not build, commit or deploy. Never open Chrome
   (the desk makes Gemini covers); never work around a 403." Writers re-check news.json titles right before writing.
4b. **Gemini covers (owner 2026-12-15, same as AerospaceQuant/RatesQuant).** `python3 pipeline/news_covers.py --todo`
   lists stories with no cover or only a generic "File photo" one; do the NEW/UPDATED stories of this slot (plus, in FULL
   slots only, up to 3 older ones from the list until it is empty). Load the Chrome tools (one ToolSearch), open a NEW tab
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
4c. **Enrichment check (owner 2026-12-17, MLQ.ai enrich_check parity).** `python3 pipeline/enrich_check.py <every new/updated
   slug>`. For each FIGURE/CHART/AGENDA/EMBED flag: send it back to the writer, patch it yourself via news_upsert
   (official graphic as `figure` + news_figures.py, chart from the table's own numbers), or log "none (why)". A
   cover + one table is the floor, not the bar. Log `enrich: N flagged, M fixed` in the desk_log line.
5. **Review + QA.** Remove anything a writer flags unverified; fix premises they flag wrong. Read every new story
   once; re-check own math. `python3 pipeline/news_figures.py` then `python3 pipeline/news_qa.py <every new/updated
   slug>`: no FAIL; act on every NOTE (visual, homepage source) unless there is a stated reason.
6. **Stamp + build.** Right before building, `python3 pipeline/stamp_live.py <this slot's slugs>` (PENDING publishedAt/updatedAt become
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
11. **Top up the schedule.** CronList. Every slot in `pipeline/desks/rotation.json` in the next 24 hours
    (weekday_slots Mon-Fri, weekend_slots Sat/Sun, by the CET date of the slot) must have a one-shot cron
    (`recurring: false`) with prompt `ForecastQuant newsroom slot <HH:MM CET> <label>: read
    /Users/peterfoy/code/forecastquant/pipeline/AUTORUN.md and follow it exactly.` Create missing ones. No recurring
    crons. Questions for the owner go in plain chat text, never a pop-up dialog (it blocks scheduled jobs).

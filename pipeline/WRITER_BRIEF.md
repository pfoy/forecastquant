# ForecastQuant Writer Brief (shared by every newsroom writer agent)

Adapted 2026-12-14 from the AerospaceQuant/DollarQuant briefs and MLQ.ai's newsroom rules.

Repo: /Users/peterfoy/code/forecastquant. Stories live in ONE file, `src/data/news.json` (an array, newest first
by `publishedAt`). Insert or patch ONLY with `python3 pipeline/news_upsert.py <file.json>` (it takes a lock; other
writers run in parallel). Never hand-edit news.json. Read 2 recent stories first and check every title in
news.json right before writing so you never duplicate one.

Coverage: US and world weather that people feel today, plus the science and data behind it. Data the site already
has (use it, link it): `src/data/alerts.json` (NWS alerts, /alerts/), `src/data/earthquakes.json` (USGS M4.5+ 7 days,
/earthquakes/), `src/data/space_weather.json` (SWPC Kp, solar wind, scales, /space-weather/),
`src/data/us_cities.json` (degree days, /cities/), `src/data/states.json` (/states/<slug>/), `src/data/facts.ts`
(official reference figures with sources), calculators (/calculators/<slug>/), guides (/guides/<slug>/).

## Desks (the `category` field must be exactly one of these; list lives in `src/data/desks.ts`)
- **Severe Weather**: tornadoes, severe thunderstorms, winter storms, blizzards, ice, floods, heat, cold, high wind, fire weather.
- **Hurricanes & Tropics**: tropical cyclones anywhere (NHC, CPHC, JTWC, other RSMCs), storm surge, marine hazards.
- **Earthquakes & Volcanoes**: significant quakes, tsunami messages, eruptions and volcano alert-level changes.
- **Space Weather & Skywatch**: geomagnetic storms, auroras, solar flares and CMEs, meteor showers, eclipses.
- **Climate & Outlooks**: NOAA/NCEI and Copernicus monthly reports, CPC outlooks, ENSO, records, drought, snowpack.
- **Weather Impacts**: power outages, travel and flight disruption, energy demand, FEMA declarations, damage and insurance.
One desk per story: pick what the story is mainly about (a blizzard is Severe Weather; the FEMA declaration after it
is Weather Impacts). A new desk needs the owner's approval.

## Hard rules
- **Primary sources, exact pages.** Every fact, number, time and quote comes from a page you actually fetched.
  Cite the exact product: the NWS alert (`api.weather.gov/alerts/<id>`) or the office's forecast page, Area
  Forecast Discussion, Public Information Statement (snow/rain/wind totals) or Local Storm Report; the SPC outlook,
  watch or storm-report page for that date; the NHC advisory; the USGS event page
  (`earthquake.usgs.gov/earthquakes/eventpage/<id>`, with its PAGER and ShakeMap tabs); the HVO/AVO notice; the
  SWPC alert/forecast; the NCEI report for that month; the Copernicus bulletin; the FEMA declaration page. Never a
  homepage like `https://www.weather.gov/` or a raw feed alone. Never news.google.com redirects.
- One independent outlet is fine as a second source (casualties abroad, damage reports, quotes from officials).
- **No official page? Two reputable outlets that agree clear the bar** (AP, Reuters, BBC, NYT/WaPo/WSJ, major local
  TV/papers): attribute every outlet-sourced fact by name ("according to AP and WRAL") and link the exact articles.
  Use this for pileups, deaths, closures, outages, foreign disasters. Prefer the official product whenever one exists.
  Death and injury tolls abroad: cite the government or state media figure via a reputable outlet, attribute it
  ("state broadcaster CCTV said"), and give the time it was reported.
- Your training data predates these events: never fill gaps from memory. If a page blocks you (403/401/429), do not
  use search-snippet text as fact and do not retry it with another tool, mirror or cache: use another official
  source or drop the claim. Never call a site's hidden backend/data API with cookies, session tokens or guessed
  paths; never probe guessed URLs after a block. Writers never open Chrome (only the desk does, for Gemini covers). If the story can't be verified, skip it and say why.
- **Forecasts are forecasts.** Name who issued it and when ("the NWS office in Chicago forecast 1 to 3 inches by
  Monday evening in its 4 a.m. CST update"). Give ranges as issued. Times in local time with the zone, plus UTC
  where a global audience matters (quakes, space weather).
- **Live counts are dated.** Alert counts, Kp, solar wind and quake lists change by the minute: say "as of <time>".
  Big round-ups of live counts ("NWS has 655 active alerts") are not a story on their own; the hazard behind them is.
- Own math (snow-to-liquid ratio, energy of a quake vs another, degree-day cost) is fine; label it as ForecastQuant's
  calculation.
- Zero em dashes. No hype: never massive, monster, snowmageddon, snowpocalypse, epic, apocalyptic, stunning,
  unprecedented (unless an official record says so), skyrocket, plummet, landscape, delve, game-changer. "Bomb
  cyclone" only when the agency uses it, with the pressure drop.
- **Headline (MLQ.ai rules)**: sentence case (capitals only for the first word and proper nouns), 55-75
  characters, front-load the place or big name + ONE concrete number or the urgent hook, so mobile Discover doesn't
  cut the punchline. Move secondary clauses into the excerpt. A plain news sentence (who/what + where + number), not
  rigid: if accuracy needs 80-90 chars, keep it. No "Tag: what happened" colon formula, no "what to know", no Title
  Case, never end with ", Reuters reports"/", AccuWeather says" (put the outlet in the excerpt and first sentence;
  named official sources like "NWS says", "USGS says" are fine). Good: "Up to 6 inches of snow hits Missouri to
  Michigan as Chicago eyes first snow", "Boston braces for 65 mph gusts tonight under high wind warnings". Bad:
  "Chicago Snow: What to Know", "Winter Storm Slams Midwest, AccuWeather Reports".
- **Times: never set `publishedAt` or `updatedAt` yourself** (owner 2026-12-14: backdated and future-dated stories
  are not allowed). news_upsert.py marks a new story's publishedAt and a content update's updatedAt as "PENDING", and
  the editor stamps the real go-live time right before deploy (pipeline/stamp_live.py). The body says when the event
  happened ("struck at 5:13 a.m. local time on Monday"), and "Update (Dec 14, 8:15 a.m. ET)" labels give the time the
  new facts are as of. `author`: "ForecastQuant Weather Desk",
  "ForecastQuant Seismic Desk", "ForecastQuant Space Weather Desk" or "ForecastQuant Climate Desk". `readTime`:
  "N min read". 3 `keyTakeaways`. `excerpt` <= 200 chars with the payoff (where, when, how much).
- **Depth follows the story (MLQ rule: don't be thin, don't pad).** A fast service hit can be 300-450 words if it
  answers where, when, how much and what next; a big event (deadly quake, outbreak, major storm, record) runs 600-900
  words with context from primary data (history, comparisons, what to watch). Speed matters for hits: ship the
  service story fast, then UPDATE it as totals and outcomes come in.
- `body`: 4-8 plain-text paragraphs (no HTML, no markdown). Paragraph 1 carries the service payoff (who is
  affected, when, how much). The last paragraph points readers to the matching live page or calculator by name and path. Any site path
  written as `/section/slug/` (with trailing slash, after a space or parenthesis) renders as an internal link: use
  2-4 that exist (`ls dist` or src/pages; states from src/data/states.json; related `/news/<slug>/`).
- **Cover** (owner 2026-12-15: Gemini covers like the sister desks when there is no good real photo). Never reused
  from another story. Two paths:
  1. **A real image of THIS event** (best for weather): NOAA/NESDIS GOES or NASA satellite image of this storm, a
     USGS/HVO photo of this eruption, an NWS damage-survey photo (US government, public domain):
     `python3 pipeline/news_figures.py --cover-url <url> --slug <slug> --credit "NOAA/NESDIS" --credit-url <page>`;
     or NASA library (`--nasa-search "<query>"` then `--nasa <id> --slug <slug> --cover`); or a Commons photo of
     this event (`--commons-search` / `--commons "File:..." --slug <slug> --cover`, license checked).
  2. **Otherwise (forecasts, outlooks, explainers, sky events, or only a generic "file photo" of some other
     event exists): a Gemini cover.** Leave `image` unset and give `imagePrompt`: one concrete photorealistic scene
     that fits the story (e.g. "lake effect snow bands sweeping over a small Ohio town's snow-covered main street at
     dusk, plows working"), no text, no logos, no real people as the focus, no named landmarks (Gemini refuses
     them), and not a scene recent covers used (`python3 pipeline/news_covers.py --prompts`). Also give `imageAlt`
     describing that scene. The desk generates it in Gemini in Chrome; writers never open Chrome themselves.
  `imageAlt` says what the image actually shows.
- Finish with `python3 pipeline/news_qa.py <your-slug>`; fix every FAIL and act on every NOTE (or say why not).

## Visuals where they fit (MLQ.ai model)
Not a quota: a short brief with nothing to show needs nothing. But never skip a visual on a story that obviously
calls for one. Every visual is official or primary-source, never decorative, and links to its source. Put it next
to the paragraph it supports: each entry of the story's `exhibits` array has `"after": N` (render after body
paragraph N, 0-based; -1 = before the first paragraph) plus ONE kind (schema in `src/components/StoryExhibit.astro`
and `ChartFigure.astro`).

1. **Official forecast graphic** (the single most useful weather visual): SPC Day 1-3 outlook map, NHC cone/track
   graphic, WPC snowfall probability or key-messages graphic, a NWS office's "weather story" image, CPC outlook map,
   SWPC aurora oval forecast, USGS ShakeMap or PAGER image. `{"after": 1, "figure": {"fetch": "<https image URL>",
   "alt": "...", "caption": "Fact-first caption with issue time.", "source": "NOAA/NWS Storm Prediction Center",
   "sourceUrl": "<product page>"}}` then run `python3 pipeline/news_figures.py`. Caption says when it was issued:
   forecasts age fast.
2. **Satellite or photo of the event**: GOES/NASA imagery of this storm, a USGS photo of this eruption (credited).
3. **Official posts**: when an NWS office, NOAA, NHC, SPC, USGS, SWPC, FEMA or a governor posted the key update on
   X, embed it (`"embed": {"type": "x", "url": "https://x.com/<account>/status/<id>"}`) instead of paraphrasing.
   Official YouTube briefings (NHC, NOAA, NASA, USGS) as `"embed": {"type": "youtube", ...}`. Only the original
   account, never a repost, fan or aggregator account, never a downloaded video.
4. **Totals and lists**: a `table` (<= 5 columns) of the top official totals by place from the NWS Public
   Information Statement (snow, rain, wind gusts), the mainshock + largest aftershocks (time UTC, magnitude, depth),
   storm reports by state, or FEMA-declared counties. Values exactly as published.
5. **Numbers that compare or change**: a `chart` (`hbar` rankings, `bar` magnitudes from zero, `line` change over
   time; one measure, <= 4 series, every number from a cited source or our data files; `footnote` says what was
   counted, where from, and the date): Kp by 3-hour period from `space_weather.json`, monthly temperature
   anomalies from NCEI/Copernicus, HDD by city from `us_cities.json`, quake magnitudes from `earthquakes.json`.
6. **A strong verbatim quote** from a named official (forecaster discussion, governor, USGS scientist) from a page
   you fetched: `"quote": {"text": "...", "attribution": "Name", "role": "Title, Organization"}`.
7. **Timing**: `agenda` for hour-by-hour or day-by-day timing (`{"title": "...", "items": [{"date": "Mon 6 p.m.
   CT", "title": "...", "detail": "..."}]}`): storm arrival, peak aurora window, meteor shower peak, NHC advisory times.

In your report, say which visual each story got, or "none (why)".

**Enrichment bar (owner 2026-12-17: "tables/cover photos are table stakes ... only if relevant, check mlq").**
A cover plus one table is the floor, not the job. Audit of Dec 16-17: 58/63 stories had a table, but only 6 had
an official graphic, 2 a chart and 0 an embed. MLQ.ai stories carry the source's own visual and a chart whenever
the numbers have a shape. So, when relevant (never forced on a short brief with nothing to show):
- Story type has an official graphic product (snow -> WPC winter probabilities / NWS office "expected snowfall"
  or "weather story"; severe -> SPC outlook or the NWS survey track map; quake -> USGS ShakeMap/PAGER; aurora ->
  SWPC aurora forecast image; outlook -> CPC map; drought -> USDM map; tides -> NOAA tide plot; eclipse -> NASA
  path map): attach it as a `figure`. That is the first visual, before any table.
- A table with 4+ numeric rows (totals by town, quake sequence, gusts, lows, rankings, history by year): add the
  matching `chart` from the same numbers (hbar for rankings, bar from zero for magnitudes, line for change).
- Timing-driven stories (arrival, peak, window): an `agenda`.
- An official post or briefing that carries the news: an `embed` of the original.
  The desk's `$W/xposts.txt` (pipeline/xembeds.py) lists recent original posts from NWS/NOAA/SPC/WPC/NHC/SWPC/USGS
  and the relevant NWS offices; a `[photo]`/`[video]` post from the office whose product you cite is usually the
  best embed. Cite the product for facts; the post is the visual.
- Stories over ~700 words usually carry 2-3 visuals. Run `python3 pipeline/enrich_check.py <slug>` before you
  report and either fix each flag or say "none (why)".

## Updates (same slug, never a duplicate)
A real new development on a live story (new totals, a watch upgraded to a warning, the death toll revised, the
storm made landfall, a forecast busted) is an UPDATE: patch the story via news_upsert.py with `updatedAt` (ISO
UTC), a first body paragraph "Update (Dec 14, 3 p.m. ET): ..." with the new fact and its source, fixed text
wherever the update makes it wrong, and an exhibit if the update has one (totals table, landfall post).

## Report back
Per story: slug, desk, headline (chars), visuals, sources, cover + credit; then anything unverified,
dropped, or where the premise differed.

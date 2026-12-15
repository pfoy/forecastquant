# ForecastQuant hits desk (2026-12-14, modelled on MLQ.ai's and DollarQuant's hits desks)

Owner 2026-12-14: "you are probably being too cautious with stories". MLQ's rule applies: **more shots on hits.**
The KPI is hits (stories with real Discover traction), not story count, and hits only come from taking shots. MLQ's
top 10 stories drew 53% of Discover clicks; hits cluster (when Discover pushes a topic, more stories on it get
pushed), and Discover gives a story ~3 days, 73% of it in days 0-1. Signals set the agenda in this lane: read them
FIRST, then fill from the official layer.

Weather is one of Google Discover's biggest lanes. Discover gives a story about 3 days, most of it in days 0-1, so
speed matters: the hits lane runs inside EVERY newsroom slot (AUTORUN step 2).

## What a weather hit looks like
- **A hazard people feel today or this week**: snow, ice, blizzard, tornado, flood, heat, arctic cold, high wind,
  a damaging quake, a tsunami alert, an eruption, northern lights farther south than usual, a meteor shower tonight.
- **A place readers know**: a big metro (Chicago, NYC, Denver, Dallas...), a state, a region, an interstate, a
  holiday trip (Christmas travel, Thanksgiving).
- **ONE striking official number**: inches, mph gusts, degrees/wind chill, magnitude, Kp/G-scale, customers without
  power, flights cancelled, deaths.
- **Surprise or stakes**: first snow of the season, record, first since <year>, warning upgraded, state of
  emergency, "visible as far south as".
- Proven shapes: "How much snow <city> gets and when", "Where the northern lights may be visible tonight",
  "<M> quake in <place>: what USGS says about shaking and aftershocks", "<storm> cuts power to N customers".

## Run (every slot)
1. `python3 pipeline/hitscan.py $W --hours <since last slot, 3-8>`: weather Discover sites (Weather.com, Fox
   Weather, AccuWeather, USA Today, Newsweek, CBS, WaPo via Google News), Google News top + hit-shaped packs
   (winter, severe, flood, heat/cold, quake, aurora, tropics, impacts, sky) Google Trends US (each run is appended to `.runs/trends_history.jsonl`; terms seen in the last 36h but no longer in
   the feed print as `earlier`), and Wikipedia's most-viewed weather/disaster articles. Clustered (xN =
   sources), scored on hit traits, marked new/maybe/COVERED against src/data/news.json.
   - Demand signals first. Build every hit on the official product when one exists (NWS forecast/AFD/
     warning/PNS, SPC, NHC, USGS event page, SWPC, FEMA); otherwise two reputable outlets that agree (attributed by
     name, per WRITER_BRIEF). Write our own service angle with the number.
2. **Take 3-8 hit-shaped shots per slot** when the signals support them (0 only when nothing trends and nothing
   official is happening). Any desk counts. Pick hit-shaped `new` rows with an official product behind them.
   A trending weather topic with an official forecast IS a story: a big metro's snow/ice/cold/heat/wind forecast
   ("How much snow Chicago gets Monday and when"), a holiday-travel forecast, "can I see the northern lights tonight"
   (SWPC watch or Kp >= 5 forecast, with the states named in SWPC's own viewing guidance), a meteor shower or eclipse
   tonight, a widely felt quake (even M4 if thousands felt it in a metro), a viral event with an official
   explanation (a fireball: AMS reports; a sonic boom; a frost quake). Typical picks: a metro's first or biggest snow
   with the NWS forecast range and timing; a tornado or flood event with SPC/NWS reports; a deadly or widely felt
   quake (USGS PAGER, felt reports, aftershock forecast); an aurora watch (SWPC G-scale + Kp + our latitude math);
   a record (NWS climate report); a big outage or travel disruption (utility/state figures + NWS cause).
   - Combine: three local stories about the same storm are ONE ForecastQuant story covering the whole storm, with a
     table of the official forecast or totals by city.
   - Follow the cluster: when one of our stories surges or a topic is trending on several Discover sites, a second
     angle on it (the forecast became totals, the next city, the travel impact, the record) is a good shot.
   - Skip only: opinion, wishcasting with no official product at all (beyond CPC's 8-14 day outlook), foreign items
     with no reputable source, celebrity gossip (weather at a big game IS in), and anything we already have (UPDATE instead).
3. Headline: MLQ rules (WRITER_BRIEF): sentence case, 55-75 chars, front-load the place or big name plus ONE
   number; the payoff in paragraph 1 (where, when, how much). Never clickbait: the number must be in the official
   source. Use `hitscan.py --faq "<term>"` for the questions people are typing and answer them in the story.
4. **Follow-ups on our own live stories**: forecast became totals, warning upgraded, toll revised, aurora happened
   (with an official photo/post): UPDATE the story (WRITER_BRIEF "Updates"). Aim for 3-8 hit shots per slot.
5. Log the hits picks in the slot's log line (`hits: ...`).

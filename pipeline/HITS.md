# ForecastQuant hits desk (2026-12-14, modelled on MLQ.ai's and DollarQuant's hits desks)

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
   (winter, severe, flood, heat/cold, quake, aurora, tropics, impacts, sky) and Google Trends US. Clustered (xN =
   sources), scored on hit traits, marked new/maybe/COVERED against src/data/news.json.
   - These are DEMAND signals only: never cite them. Build every hit on the official product (NWS forecast/AFD/
     warning/PNS, SPC, NHC, USGS event page, SWPC, FEMA) and write our own service angle with the official number.
2. Pick hit-shaped `new` rows with an official product behind them. Typical picks: a metro's first or biggest snow
   with the NWS forecast range and timing; a tornado or flood event with SPC/NWS reports; a deadly or widely felt
   quake (USGS PAGER, felt reports, aftershock forecast); an aurora watch (SWPC G-scale + Kp + our latitude math);
   a record (NWS climate report); a big outage or travel disruption (utility/state figures + NWS cause).
   - Combine: three local stories about the same storm are ONE ForecastQuant story covering the whole storm, with a
     table of the official forecast or totals by city.
   - Skip: generic "forecast for today" local posts, opinion, wishcasting ("could see snow next week" with no
     official product), foreign items with no official source we can reach, celebrity/sports weather angles.
3. Headline 55-80 chars, front-load the place plus ONE number; the payoff in paragraph 1 (where, when, how much).
   Never clickbait: the number must be in the official source.
4. **Follow-ups on our own live stories**: forecast became totals, warning upgraded, toll revised, aurora happened
   (with an official photo/post): UPDATE the story (WRITER_BRIEF "Updates"). Zero is normal.
5. Log the hits picks in the slot's log line (`hits: ...`).

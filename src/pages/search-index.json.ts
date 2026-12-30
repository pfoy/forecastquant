import type { APIRoute } from 'astro';
import { CALCULATORS } from '../config';
import { getAllNews, getAllGuides, getAllStates } from '../lib/content';
import citiesData from '../data/us_cities.json';
import resData from '../data/reservoirs.json';
import tidesData from '../data/tides.json';

export const GET: APIRoute = () => {
  const items = [
    { type: 'Tracker', title: 'Live US Severe Weather Alerts (NOAA NWS)', url: '/alerts/', excerpt: 'Real-time Extreme, Severe, and Moderate weather warnings and watches across the United States.' },
    { type: 'Tracker', title: 'US State Weather & Severe Alert Hubs (All 50 States + DC)', url: '/states/', excerpt: 'State-by-state live NOAA NWS alerts, annual HDD/CDD climate normals, seismic risk, and aurora Kp visibility thresholds.' },
    { type: 'Tracker', title: 'Global M4.5+ Earthquake Monitor (USGS)', url: '/earthquakes/', excerpt: 'Live 7-day USGS global seismic events with magnitude, depth, coordinates, and tsunami alerts.' },
    { type: 'Tracker', title: 'Aurora & Space Weather Telemetry (NOAA SWPC)', url: '/space-weather/', excerpt: 'Live Planetary Kp index, solar wind speed, IMF Bt/Bz, and 3-day G/S/R storm scales.' },
    { type: 'Tracker', title: 'Top 500 US Cities Weather, AQI, UV & Heating Degree Days', url: '/cities/', excerpt: 'Live temperatures, barometric pressure, dew point, US AQI, UV peak, pollen, sunrise/sunset, and 65 F HDD/CDD across 500 US cities.' },
    { type: 'Tracker', title: 'Live US Air Quality (AQI & PM2.5) Rankings', url: '/air-quality/', excerpt: 'Top 500 US cities ranked by live US AQI, PM2.5, PM10, Ozone, and NO2.' },
    { type: 'Tracker', title: 'Live US Daily UV Index Rankings', url: '/uv-index/', excerpt: 'Top 500 US cities ranked by daily UV index peak and EPA solar protection tier.' },
    { type: 'Tracker', title: 'US Pollen & Allergy Index Rankings', url: '/pollen/', excerpt: 'Top 500 US cities ranked by grass, birch/tree, and ragweed pollen indices.' },
    { type: 'Tracker', title: 'US Sunrise, Sunset & Daylight Duration Table', url: '/sunrise-sunset/', excerpt: 'Top 500 US cities ranked by daily sunrise, sunset, and exact daylight hours.' },
    { type: 'Tracker', title: 'Top 100 U.S. Reservoirs & Lake Levels (USGS / CDEC)', url: '/reservoirs/', excerpt: 'Live daily water elevation, acre-feet storage, and percent of capacity for Lake Mead, Lake Powell, Lake Shasta, Lake Oroville, and 100 major U.S. reservoirs.' },
    { type: 'Tracker', title: 'Live U.S. Drought Monitor (D0-D4) State & County Tracker', url: '/drought-monitor/', excerpt: 'Official weekly U.S. Drought Monitor area percentages across CONUS, all 50 states plus DC, and the Top 150 drought-impacted counties.' },
    { type: 'Tracker', title: 'Live Hurricane & Tropical Cyclone Tracker (NOAA NHC)', url: '/hurricanes/', excerpt: 'Live NOAA NHC active Atlantic and East Pacific storms, 2026-2027 storm names, Saffir-Simpson wind scale, and historical season benchmarks.' },
    { type: 'Tracker', title: 'Live U.S. Active Wildfires Tracker (NIFC)', url: '/wildfires/', excerpt: 'Real-time NIFC active U.S. wildfire incidents, acres burned, percent containment, state breakdown, and smoke/AQI links.' },
    { type: 'Tracker', title: 'Live Tornado, Hail & Severe Storm Reports (NOAA SPC)', url: '/tornadoes/', excerpt: '14-day rolling NOAA Storm Prediction Center tornado, hail, and damaging wind storm reports plus active NWS watches.' },
    { type: 'Tracker', title: 'U.S. Coastal Tide Charts & Buoy Water Temps (Top 250 NOAA Stations)', url: '/tides/', excerpt: '48-hour High/Low MLLW tide tables, water temperatures, and NDBC buoy wind/wave heights across 250 U.S. coastal and Great Lakes stations.' },
    { type: 'Tracker', title: 'USDA 2023 Plant Hardiness Zone & Frost Dates ZIP Lookup', url: '/hardiness-zones/', excerpt: 'Instant lookup across all 39,921 U.S. ZIP codes for official USDA 2023 Plant Hardiness Zones, annual extreme minimum temperatures, and spring/fall frost dates.' },
    ...tidesData.stations.map((t) => ({
      type: 'Tide Station',
      title: `${t.name}, ${t.state} Tide Chart & Water Temperature (NOAA #${t.stationId})`,
      url: `/tides/${t.slug}/`,
      excerpt: `${t.regionType}: water temp ${t.waterTempF !== null ? `${t.waterTempF} F` : 'monitored'}, ${t.nextHigh ? `next high ${t.nextHigh.heightFt} ft` : 'lake gauge'}.`,
    })),
    ...resData.reservoirs.map((r) => ({
      type: 'Reservoir',
      title: `${r.name} (${r.state}) Water Level & Storage Capacity`,
      url: `/reservoirs/${r.slug}/`,
      excerpt: `${r.river} (${r.sourceAgency}): elevation ${r.elevationFt ?? 'N/A'} ft, storage ${r.storageAf ? r.storageAf.toLocaleString() + ' AF' : 'level monitored'}.`,
    })),
    ...getAllStates().map((s) => ({
      type: 'State Hub',
      title: `${s.name} (${s.code}) Weather Alerts, Climate Normals & Aurora Kp`,
      url: `/states/${s.slug}/`,
      excerpt: `${s.region} live NOAA NWS alerts, ${s.annualHdd} HDD / ${s.annualCdd} CDD normals, and Kp ${s.auroraKpHorizon}+ aurora visibility.`,
    })),
    ...citiesData.cities.map((c) => ({
      type: 'City',
      title: `${c.city}, ${c.state} Weather, 7-Day Forecast, AQI, UV & Pollen`,
      url: `/cities/${c.slug}/`,
      excerpt: `${c.tempF} F (${c.condition}), US AQI ${c.usAqi} (${c.aqiCategory}), UV peak ${c.uvMax}, sunrise ${c.sunrise}, sunset ${c.sunset}.`,
    })),
    ...CALCULATORS.map((c) => ({
      type: 'Calculator',
      title: c.title,
      url: `/calculators/${c.slug}/`,
      excerpt: c.description,
    })),
    ...getAllNews().map((n) => ({
      type: 'News',
      title: n.title,
      url: `/news/${n.slug}/`,
      excerpt: n.excerpt,
    })),
    ...getAllGuides().map((g) => ({
      type: 'Guide',
      title: g.title,
      url: `/guides/${g.slug}/`,
      excerpt: g.excerpt,
    })),
  ];

  return new Response(JSON.stringify(items), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
};

import type { APIRoute } from 'astro';
import { CALCULATORS } from '../config';
import { getAllNews, getAllGuides } from '../lib/content';

export const GET: APIRoute = () => {
  const items = [
    { type: 'Tracker', title: 'Live US Severe Weather Alerts (NOAA NWS)', url: '/alerts/', excerpt: 'Real-time Extreme, Severe, and Moderate weather warnings and watches across the United States.' },
    { type: 'Tracker', title: 'Global M4.5+ Earthquake Monitor (USGS)', url: '/earthquakes/', excerpt: 'Live 7-day USGS global seismic events with magnitude, depth, coordinates, and tsunami alerts.' },
    { type: 'Tracker', title: 'Aurora & Space Weather Telemetry (NOAA SWPC)', url: '/space-weather/', excerpt: 'Live Planetary Kp index, solar wind speed, IMF Bt/Bz, and 3-day G/S/R storm scales.' },
    { type: 'Tracker', title: '20-City US Weather & Heating Degree Days', url: '/cities/', excerpt: 'Current temperatures, barometric pressure, peak winds, and 65 F base HDD/CDD across 20 US metros.' },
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

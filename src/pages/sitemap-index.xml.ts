import type { APIRoute } from 'astro';
import { SITE_URL, CALCULATORS } from '../config';
import { getAllNews, getAllGuides, getAllStates } from '../lib/content';
import citiesData from '../data/us_cities.json';
import resData from '../data/reservoirs.json';
import tidesData from '../data/tides.json';

export const GET: APIRoute = () => {
  const today = new Date().toISOString().slice(0, 10);
  const staticUrls = [
    '/',
    '/alerts/',
    '/states/',
    '/earthquakes/',
    '/space-weather/',
    '/cities/',
    '/air-quality/',
    '/uv-index/',
    '/pollen/',
    '/sunrise-sunset/',
    '/reservoirs/',
    '/drought-monitor/',
    '/hurricanes/',
    '/wildfires/',
    '/tornadoes/',
    '/tides/',
    '/hardiness-zones/',
    '/calculators/',
    '/news/',
    '/guides/',
    '/about/',
    '/methodology/',
    '/editorial-policy/',
    '/contact/',
    '/privacy/',
    '/terms/',
    '/search/',
  ];

  const stateUrls = getAllStates().map((s) => `/states/${s.slug}/`);
  const cityUrls = citiesData.cities.map((c) => `/cities/${c.slug}/`);
  const reservoirUrls = resData.reservoirs.map((r) => `/reservoirs/${r.slug}/`);
  const tideUrls = tidesData.stations.map((t) => `/tides/${t.slug}/`);
  const calcUrls = CALCULATORS.map((c) => `/calculators/${c.slug}/`);
  const newsUrls = getAllNews().map((n) => ({
    path: `/news/${n.slug}/`,
    lastmod: n.publishedAt.slice(0, 10),
  }));
  const guideUrls = getAllGuides().map((g) => ({
    path: `/guides/${g.slug}/`,
    lastmod: g.updatedAt.slice(0, 10),
  }));

  const entries = [
    ...staticUrls.map((p) => ({ path: p, lastmod: today })),
    ...stateUrls.map((p) => ({ path: p, lastmod: today })),
    ...cityUrls.map((p) => ({ path: p, lastmod: today })),
    ...reservoirUrls.map((p) => ({ path: p, lastmod: today })),
    ...tideUrls.map((p) => ({ path: p, lastmod: today })),
    ...calcUrls.map((p) => ({ path: p, lastmod: today })),
    ...newsUrls,
    ...guideUrls,
  ];

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${entries
  .map((e) => `  <url><loc>${SITE_URL}${e.path}</loc><lastmod>${e.lastmod}</lastmod></url>`)
  .join('\n')}
</urlset>`;

  return new Response(xml, { headers: { 'Content-Type': 'application/xml; charset=utf-8' } });
};

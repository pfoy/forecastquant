// The fixed newsroom desks. Every news story's `category` must be exactly one of these titles
// (pipeline/news_qa.py reads this file; pipeline/WRITER_BRIEF.md lists the same six).
export interface NewsDesk {
  title: string; // = story category
  link: string;
  linkLabel: string;
  scope: string;
}

export const NEWS_DESKS: NewsDesk[] = [
  { title: 'Severe Weather', link: '/alerts/', linkLabel: 'Live NWS alerts', scope: 'Tornadoes, severe storms, winter storms, floods, heat, fire weather' },
  { title: 'Hurricanes & Tropics', link: '/calculators/hurricane-wind-pressure/', linkLabel: 'Storm wind & surge calculator', scope: 'Tropical cyclones worldwide, storm surge, marine hazards' },
  { title: 'Earthquakes & Volcanoes', link: '/earthquakes/', linkLabel: 'Live USGS quake feed', scope: 'Significant quakes, tsunami messages, volcanic eruptions and alert levels' },
  { title: 'Space Weather & Skywatch', link: '/space-weather/', linkLabel: 'Live Kp and solar wind', scope: 'Geomagnetic storms, auroras, solar flares, meteor showers, eclipses' },
  { title: 'Climate & Outlooks', link: '/guides/', linkLabel: 'Weather guides', scope: 'NOAA/NCEI and Copernicus monthly reports, CPC outlooks, ENSO, records, drought, snowpack' },
  { title: 'Weather Impacts', link: '/cities/', linkLabel: 'US city degree-day monitor', scope: 'Power outages, travel disruption, energy demand, FEMA declarations, damage and insurance' },
];

export const NEWS_CATEGORIES = NEWS_DESKS.map((d) => d.title);

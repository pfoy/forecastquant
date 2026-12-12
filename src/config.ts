export const SITE_NAME = 'ForecastQuant';
export const SITE_URL = 'https://forecastquant.com';
export const SITE_TAGLINE = 'Quantitative Weather, Severe Storms, Auroras & Seismic Intelligence';
export const SITE_DESCRIPTION =
  'Live NOAA severe weather alerts, USGS global earthquakes, SWPC aurora and solar wind telemetry, US degree-day monitors, and interactive meteorology calculators.';
export const INDEXNOW_KEY = 'fq94d21e7b8a3c5f01a6e92d4c7b83a5';
export const EDITORIAL_EMAIL = 'editorial@forecastquant.com';

export const NAV_LINKS = [
  { label: 'Alerts', href: '/alerts/' },
  { label: 'States', href: '/states/' },
  { label: 'Earthquakes', href: '/earthquakes/' },
  { label: 'Space Weather', href: '/space-weather/' },
  { label: 'US Cities', href: '/cities/' },
  { label: 'Calculators', href: '/calculators/' },
  { label: 'News', href: '/news/' },
  { label: 'Guides', href: '/guides/' },
];

export const CALCULATORS = [
  {
    slug: 'wind-chill-heat-index',
    title: 'Wind Chill & Heat Index Calculator',
    shortTitle: 'Wind Chill & Heat Index',
    category: 'Thermal Risk',
    description:
      'Compute official NOAA National Weather Service wind chill, Rothfusz heat index, frostbite timelines, and apparent temperature deltas.',
  },
  {
    slug: 'aurora-visibility',
    title: 'Aurora Viewing & Kp Latitude Calculator',
    shortTitle: 'Aurora Kp Visibility',
    category: 'Space Weather',
    description:
      'Estimate Northern Lights horizon and overhead visibility by latitude, planetary Kp index, moon illumination, and cloud cover.',
  },
  {
    slug: 'degree-days',
    title: 'Heating & Cooling Degree Days (HDD/CDD) Calculator',
    shortTitle: 'HDD / CDD & Utility Cost',
    category: 'Energy Weather',
    description:
      'Calculate official 65 F base Heating and Cooling Degree Days and translate temperature anomalies into monthly heating or AC bills.',
  },
  {
    slug: 'hurricane-wind-pressure',
    title: 'Storm Wind, Pressure & Surge Calculator',
    shortTitle: 'Storm Wind & Surge',
    category: 'Severe Storms',
    description:
      'Convert wind speed across mph, knots, and km/h, map Saffir-Simpson categories, kinetic wind pressure, and coastal surge exposure.',
  },
  {
    slug: 'earthquake-energy',
    title: 'Earthquake Magnitude & Energy Release Calculator',
    shortTitle: 'Earthquake Energy',
    category: 'Seismology',
    description:
      'Compare any two Moment Magnitudes to see seismic wave amplitude ratios, released energy multipliers, and TNT equivalent yield.',
  },
  {
    slug: 'dew-point-cloud-base',
    title: 'Dew Point & Cloud Base (LCL) Calculator',
    shortTitle: 'Dew Point & Cloud Base',
    category: 'Thermodynamics',
    description:
      'Compute meteorological dew point (Magnus-Tetens), vapor pressure, fog spread, and convective cumulus cloud base height (LCL).',
  },
  {
    slug: 'lightning-distance',
    title: 'Lightning Distance & Flash-to-Bang Calculator',
    shortTitle: 'Lightning Distance',
    category: 'Severe Storms',
    description:
      'Measure lightning strike distance in miles and km with temperature-adjusted speed of sound, a live flash-to-thunder timer, and NOAA 30-30 rules.',
  },
];

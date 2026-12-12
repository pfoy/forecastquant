// Centralized primary-source meteorological and geophysical benchmark constants.
// Every threshold, formula constant, and classification table cites its official .gov source.

export interface FactSource {
  id: string;
  agency: string;
  document: string;
  sourceUrl: string;
  verifiedDate: string;
}

export const PRIMARY_SOURCES: Record<string, FactSource> = {
  nwsWindChill: {
    id: 'nwsWindChill',
    agency: 'NOAA National Weather Service',
    document: 'Wind Chill Temperature Index (Adopted Nov 2001)',
    sourceUrl: 'https://www.weather.gov/safety/cold-wind-chill-chart',
    verifiedDate: '2026-12-12',
  },
  nwsHeatIndex: {
    id: 'nwsHeatIndex',
    agency: 'NOAA Weather Prediction Center',
    document: 'The Heat Index Equation (Rothfusz Regression, NWS Technical Attachment SR 90-23)',
    sourceUrl: 'https://www.wpc.ncep.noaa.gov/html/heatindex_equation.shtml',
    verifiedDate: '2026-12-12',
  },
  swpcScales: {
    id: 'swpcScales',
    agency: 'NOAA Space Weather Prediction Center',
    document: 'NOAA Space Weather Scales (Geomagnetic Storm G1 to G5 & Planetary Kp)',
    sourceUrl: 'https://www.swpc.noaa.gov/noaa-scales-explanation',
    verifiedDate: '2026-12-12',
  },
  nhcSaffirSimpson: {
    id: 'nhcSaffirSimpson',
    agency: 'NOAA National Hurricane Center',
    document: 'Saffir-Simpson Hurricane Wind Scale (1-Minute Sustained Wind at 10 m)',
    sourceUrl: 'https://www.nhc.noaa.gov/aboutsshws.php',
    verifiedDate: '2026-12-12',
  },
  usgsMagnitude: {
    id: 'usgsMagnitude',
    agency: 'U.S. Geological Survey',
    document: 'Earthquake Magnitude, Energy Release, and Shaking Intensity (Moment Magnitude Mw)',
    sourceUrl: 'https://www.usgs.gov/programs/earthquake-hazards/earthquake-magnitude-energy-release-and-shaking-intensity',
    verifiedDate: '2026-12-12',
  },
  nceiDegreeDays: {
    id: 'nceiDegreeDays',
    agency: 'NOAA National Centers for Environmental Information',
    document: 'Heating and Cooling Degree Days (65 F Base Standard)',
    sourceUrl: 'https://www.ncei.noaa.gov/access/monitoring/dyk/degree-days',
    verifiedDate: '2026-12-12',
  },
  nwsDewPoint: {
    id: 'nwsDewPoint',
    agency: 'NOAA National Weather Service',
    document: 'Dew Point vs. Humidity & Atmospheric Moisture Guidance',
    sourceUrl: 'https://www.weather.gov/arx/why_dewpoint_vs_humidity',
    verifiedDate: '2026-12-12',
  },
  nwsLightning: {
    id: 'nwsLightning',
    agency: 'NOAA National Weather Service',
    document: 'Lightning Safety Tips and Resources (30-30 Rule & Flash-to-Bang)',
    sourceUrl: 'https://www.weather.gov/safety/lightning',
    verifiedDate: '2026-12-12',
  },
};

export const SAFFIR_SIMPSON_SCALE = [
  { category: 'Tropical Depression', mph: '<= 38 mph', knots: '<= 33 kt', kph: '<= 62 km/h', damage: 'Organized circulation with heavy rainbands and localized coastal gustiness.' },
  { category: 'Tropical Storm', mph: '39 - 73 mph', knots: '34 - 63 kt', kph: '63 - 118 km/h', damage: 'Downed tree limbs, minor siding and awning damage, and localized power outages.' },
  { category: 'Category 1 Hurricane', mph: '74 - 95 mph', knots: '64 - 82 kt', kph: '119 - 153 km/h', damage: 'Very dangerous winds produce some roof shingle, vinyl siding, and gutter damage; power outages last days.' },
  { category: 'Category 2 Hurricane', mph: '96 - 110 mph', knots: '83 - 95 kt', kph: '154 - 177 km/h', damage: 'Extremely dangerous winds cause major roof/siding damage, uprooted shallow trees, and near-total power loss for days to weeks.' },
  { category: 'Category 3 (Major)', mph: '111 - 129 mph', knots: '96 - 112 kt', kph: '178 - 208 km/h', damage: 'Devastating damage including removal of roof decking on framed homes; electricity and water unavailable for days to weeks.' },
  { category: 'Category 4 (Major)', mph: '130 - 156 mph', knots: '113 - 136 kt', kph: '209 - 251 km/h', damage: 'Catastrophic damage with loss of most roof structure and exterior walls; power outages last weeks to months.' },
  { category: 'Category 5 (Major)', mph: '>= 157 mph', knots: '>= 137 kt', kph: '>= 252 km/h', damage: 'Catastrophic destruction of framed homes, total roof failure, and multi-month infrastructure isolation.' },
];

export const NOAA_G_SCALES = [
  { scale: 'G0 (Quiet / Unsettled)', kp: 'Kp 0 - 4', geomagLat: '>= 58 deg N', impacts: 'Normal background geomagnetic field; auroral oval confined near Alaska, northern Canada, and Arctic Scandinavia.' },
  { scale: 'G1 (Minor Storm)', kp: 'Kp 5', geomagLat: '~55 - 58 deg N', impacts: 'Weak power grid fluctuations; aurora visible across northern tier US states (MN, MI, MT, WA, ME, northern NY).' },
  { scale: 'G2 (Moderate Storm)', kp: 'Kp 6', geomagLat: '~51 - 55 deg N', impacts: 'High-latitude power voltage alarms and increased LEO satellite drag; aurora reaches New York, Idaho, Wisconsin, and Oregon.' },
  { scale: 'G3 (Strong Storm)', kp: 'Kp 7', geomagLat: '~47 - 51 deg N', impacts: 'Power system voltage corrections required; intermittent GPS and HF radio issues; aurora visible down to IL, CO, PA, and OR.' },
  { scale: 'G4 (Severe Storm)', kp: 'Kp 8 to 9-', geomagLat: '~42 - 47 deg N', impacts: 'Widespread voltage control problems and satellite surface charging; aurora reaches CA, TX panhandle, VA, and MO.' },
  { scale: 'G5 (Extreme Storm)', kp: 'Kp 9', geomagLat: '<= 40 deg N', impacts: 'Possible grid voltage collapse and multi-day HF/GPS outages; aurora pushed as far south as Florida and southern Texas.' },
];

export const USGS_MAGNITUDE_STEPS = [
  { deltaM: '+0.1', amplitudeFactor: '1.26x', energyFactor: '1.41x', example: 'M5.0 vs. M5.1' },
  { deltaM: '+0.5', amplitudeFactor: '3.16x', energyFactor: '5.62x', example: 'M5.0 vs. M5.5' },
  { deltaM: '+1.0', amplitudeFactor: '10.0x', energyFactor: '31.62x (~32x)', example: 'M5.0 vs. M6.0' },
  { deltaM: '+1.5', amplitudeFactor: '31.6x', energyFactor: '177.8x', example: 'M5.0 vs. M6.5' },
  { deltaM: '+2.0', amplitudeFactor: '100x', energyFactor: '1,000x', example: 'M5.0 vs. M7.0' },
  { deltaM: '+3.0', amplitudeFactor: '1,000x', energyFactor: '31,623x', example: 'M5.0 vs. M8.0' },
];

export const NWS_HEAT_INDEX_TIERS = [
  { range: '80 - 90 F', tier: 'Caution', guidance: 'Fatigue possible with prolonged exposure and physical activity.' },
  { range: '90 - 103 F', tier: 'Extreme Caution', guidance: 'Heat stroke, heat cramps, or heat exhaustion possible with prolonged exposure or activity.' },
  { range: '103 - 124 F', tier: 'Danger', guidance: 'Heat cramps or heat exhaustion likely; heat stroke possible with prolonged exposure.' },
  { range: '>= 125 F', tier: 'Extreme Danger', guidance: 'Heat stroke highly likely even with brief outdoor exertion.' },
];

export const NWS_WIND_CHILL_FROSTBITE = [
  { range: '32 to 0 F', tier: 'Cold / Brisk', frostbite: 'Low immediate frostbite risk; dress in windproof insulating layers.' },
  { range: '-1 to -17 F', tier: 'Very Cold', frostbite: 'Exposed skin cools rapidly; frostbite possible beyond 30 minutes at lower end.' },
  { range: '-18 to -34 F', tier: 'Wind Chill Advisory / Danger', frostbite: 'Frostbite on exposed skin in roughly 30 minutes.' },
  { range: '-35 to -54 F', tier: 'Extreme Cold Warning', frostbite: 'Frostbite on exposed skin in 10 minutes or less.' },
  { range: '<= -55 F', tier: 'Life-Threatening Cold', frostbite: 'Frostbite on exposed skin in 5 minutes or less.' },
];

export const NOAA_DEGREE_DAY_BASE_F = 65;
export const NOAA_DEGREE_DAY_BASE_C = 18.3;

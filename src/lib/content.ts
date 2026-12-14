import newsItems from '../data/news.json';
import guideItems from '../data/guides.json';
import stateItems from '../data/states.json';
import type { ChartSpec } from '../components/ChartFigure.astro';
import type { FigureSpec, EmbedSpec, QuoteSpec, TableSpec, AgendaItem } from '../components/StoryExhibit.astro';

/** An in-story visual, rendered after body paragraph `after` (0-based; -1 = before the first paragraph). */
export interface StoryExhibitSpec {
  after: number;
  figure?: FigureSpec;
  embed?: EmbedSpec;
  quote?: QuoteSpec;
  chart?: ChartSpec;
  table?: TableSpec;
  agenda?: { title?: string; items: AgendaItem[] };
}

export interface StateHazard {
  name: string;
  season: string;
  detail: string;
}

export interface StateHub {
  code: string;
  slug: string;
  name: string;
  region: string;
  lat: number;
  lon: number;
  geomagLat: number;
  auroraKpHorizon: number;
  auroraKpOverhead: number;
  annualHdd: number;
  annualCdd: number;
  avgPrecipIn: number;
  seismicRisk: string;
  wfos: string[];
  primaryHazards: StateHazard[];
  overview: string;
  neighborSlugs: string[];
}

export interface NewsArticle {
  slug: string;
  title: string;
  category: string;
  publishedAt: string;
  updatedAt?: string;
  readTime: string;
  author: string;
  image: string;
  imageAlt: string;
  imageCredit?: string;
  imageCreditUrl?: string;
  excerpt: string;
  keyTakeaways: string[];
  body: string[];
  sources: { label: string; url: string }[];
  exhibits?: StoryExhibitSpec[];
}

export interface GuideArticle {
  slug: string;
  title: string;
  category: string;
  updatedAt: string;
  readTime: string;
  image: string;
  imageAlt: string;
  excerpt: string;
  sourceKey?: string;
  relatedCalculator?: { label: string; href: string };
  keyFacts: { label: string; value: string }[];
  sections: { heading: string; paragraphs: string[] }[];
}

export function getAllNews(): NewsArticle[] {
  return [...(newsItems as NewsArticle[])].sort((a, b) =>
    b.publishedAt.localeCompare(a.publishedAt)
  );
}

export function getAllGuides(): GuideArticle[] {
  return [...(guideItems as GuideArticle[])];
}

export function getAllStates(): StateHub[] {
  return [...(stateItems as StateHub[])].sort((a, b) => a.name.localeCompare(b.name));
}

export function getStateByCode(code: string): StateHub | undefined {
  return (stateItems as StateHub[]).find((s) => s.code === code);
}

export function formatShortDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

import newsItems from '../data/news.json';
import guideItems from '../data/guides.json';

export interface NewsArticle {
  slug: string;
  title: string;
  category: string;
  publishedAt: string;
  readTime: string;
  author: string;
  image: string;
  imageAlt: string;
  excerpt: string;
  keyTakeaways: string[];
  body: string[];
  sources: { label: string; url: string }[];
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

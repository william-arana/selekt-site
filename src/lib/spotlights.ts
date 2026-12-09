import { getCollection, type CollectionEntry } from 'astro:content';
import { weeks, eventsFor, today, type LaEv } from './la';

export type Spot = CollectionEntry<'spotlights'> & { slug: string; latest: string; shows: LaEv[]; next?: LaEv; last?: LaEv; current: boolean };

/** The week shown on This week (newest archived week). */
export const currentWeek = weeks[0]?.id || '';

/** Every spotlight, with its LA shows. Current week first, then newest. */
export async function spotlights(type?: 'artist' | 'label'): Promise<Spot[]> {
  const list = (await getCollection('spotlights')).filter((s) => !type || s.data.type === type).map((s) => {
    const slug = s.id.split('/').pop()!;
    const shows = eventsFor(s.data.type, slug);
    const latest = [...s.data.weeks].sort().pop()!;
    return {
      ...s, slug, latest, shows,
      next: shows.find((e) => e.date >= today),
      last: [...shows].reverse().find((e) => e.date < today),
      current: latest === currentWeek,
    };
  });
  // Within a week: by first show date, then name.
  const first = (s: Spot) => (s.shows.find((e) => e.date >= s.latest) || s.shows[0])?.date || '';
  return list.sort((a, b) => b.latest.localeCompare(a.latest) || first(a).localeCompare(first(b)) || a.data.name.localeCompare(b.data.name));
}

export async function spotlightFor(type: string, slug: string) {
  return (await spotlights()).find((s) => s.data.type === type && s.slug === slug);
}

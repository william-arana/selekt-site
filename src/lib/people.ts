import people from '../data/directory.json';
import releasesRaw from '../data/releases.json';
import { family } from './genre';
import la from '../data/la.json';
import onAir from '../data/on-air.json';

export type Person = (typeof people)[number];
export type Release = {
  title: string; date: string; label: string; type?: string; cover?: string;
  links: { apple?: string; spotify?: string; beatport?: string; bandcamp?: string; deezer?: string };
};

// Our list, plus artists we've only seen on LA lineups (tier 'la'): they get pages too.
const laPeople = Object.entries(la.artists as Record<string, { name: string }>).map(([slug, v]) => ({
  name: v.name, slug, type: 'artist', tier: 'la', aliases: [] as string[], location: '', genre: '', labels: [] as string[], bandcamp: '',
}));
// Artists on a radio broadcast we list (On Air, src/data/on-air.json) who aren't on our list or an LA lineup:
// they get pages too (tier 'radio'). Radio isn't an LA show, so this never touches the LA counters.
const known = new Set([...(people as Person[]), ...(laPeople as Person[])].filter((p) => p.type === 'artist').flatMap((p) => [p.name, ...p.aliases]).map((n) => n.toLowerCase()));
const radioPeople = [...new Set((onAir as { slots: { artists: string[] }[] }[]).flatMap((s) => s.slots.flatMap((sl) => sl.artists)))]
  .filter((n) => !known.has(n.toLowerCase()))
  .map((name) => ({ name, slug: name.toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''), type: 'artist', tier: 'radio', aliases: [] as string[], location: '', genre: '', labels: [] as string[], bandcamp: '' }));
export const all = [...(people as Person[]), ...(laPeople as Person[]), ...(radioPeople as Person[])];
export const releases = releasesRaw as Record<string, Release[]>;

const base = import.meta.env.BASE_URL.replace(/\/$/, '');
const DIR: Record<string, string> = { label: 'labels', artist: 'artists', promoter: 'promoters', venue: 'venues' };
export const pageUrl = (p: { slug: string; type: string }) => `${base}/${DIR[p.type] || 'artists'}/${p.slug}/`;
export const bySlug = new Map(all.map((p) => [`${p.type}:${p.slug}`, p]));  // key: 'artist:slug' / 'label:slug'

// Label names in tags and on stores rarely match exactly ("Dolma Records" vs "Dolma"), so match loosely.
const norm = (s: string) => s.toLowerCase()
  .replace(/\(.*?\)/g, ' ')
  .replace(/\b(records?|recordings?|music|rec|recs|rcrds|limited|ltd|llc|inc|gmbh|imprint|label|uk|us)\b/g, ' ')
  .replace(/[^a-z0-9]+/g, '');
const labelIndex = new Map<string, Person>();
for (const p of all) {
  if (p.type !== 'label') continue;
  for (const n of [p.name, ...p.aliases]) { const k = norm(n); if (k && !labelIndex.has(k)) labelIndex.set(k, p); }
}
export const findLabel = (name: string) => labelIndex.get(norm(name));

export const genreOf = (p: Person) => family(p.genre);

/** Artists on the list whose own tags put them on this label. */
export const artistsOnLabel = (label: Person) => {
  const keys = new Set([label.name, ...label.aliases].map(norm));
  return all.filter((p) => p.type === 'artist' && (p.labels || []).some((l) => keys.has(norm(l))));
};

const nameIndex = new Map<string, Person>();
for (const p of all) for (const n of [p.name, ...p.aliases]) { const k = `${p.type}:${n.toLowerCase()}`; if (!nameIndex.has(k)) nameIndex.set(k, p); }
/** Look a name up; prefers the given type (artist by default) and falls back to the other. */
export const findByName = (n: string, prefer: 'artist' | 'label' = 'artist') => {
  const k = n.trim().toLowerCase();
  return nameIndex.get(`${prefer}:${k}`) || nameIndex.get(`${prefer === 'artist' ? 'label' : 'artist'}:${k}`);
};

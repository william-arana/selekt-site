// Everything we've seen on the LA shows we list: artists not on our list yet, promoters, venues,
// and every archived week (src/data/weeks/*.json, written by scripts/weekly_19hz.py).
import la from '../data/la.json';
import type { Ev } from './week';

export type Ref = { name: string; slug: string; type: string; as?: string; la?: boolean };
export type LaEv = Ev & { lineup?: Ref[]; promoters?: Ref[]; venue_slug?: string; address?: string; source?: { label: string; url: string } };  // source: set when a show was added by hand, not read from 19hz
export type Week = { id: string; from: string; to: string; listings_read: number; events: LaEv[] };

const files = import.meta.glob('../data/weeks/*.json', { eager: true, import: 'default' }) as Record<string, Omit<Week, 'id'>>;
export const weeks: Week[] = Object.entries(files)
  .map(([p, w]) => ({ id: p.split('/').pop()!.replace('.json', ''), ...w }))
  .sort((a, b) => b.id.localeCompare(a.id));

// SLKT Weekly issue numbers: the first Monday issue is 001, counting up. Re-runs of a week keep its number.
const MONS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
export const issueNo = (w: Week) => String(weeks.length - weeks.findIndex((x) => x.id === w.id)).padStart(3, '0');
// "Dec 7–13" or "Nov 30 – Dec 6"
export const issueDates = (w: Week) => {
  const [, m1, d1] = w.from.split('-').map(Number); const [, m2, d2] = w.to.split('-').map(Number);
  return m1 === m2 ? `${MONS[m1 - 1]} ${d1}–${d2}` : `${MONS[m1 - 1]} ${d1} – ${MONS[m2 - 1]} ${d2}`;
};
// "Issue 002 · Dec 7–13, 2026"
export const issueLine = (w: Week) => `Issue ${issueNo(w)} · ${issueDates(w)}, ${w.to.slice(0, 4)}`;
// Email subject / feed title: "[SLKT] 002 · Dec 7–13"
export const issueSubject = (w: Week) => `[SLKT] ${issueNo(w)} · ${issueDates(w)}`;

// Each show once (a show can appear in two overlapping weeks; the newer week wins).
const seen = new Set<string>();
export const allEvents: LaEv[] = [];
for (const w of weeks) for (const e of w.events) {
  const k = `${e.date}|${e.title}|${e.venue}`;
  if (!seen.has(k)) { seen.add(k); allEvents.push(e); }
}
allEvents.sort((a, b) => a.date.localeCompare(b.date) || a.time.localeCompare(b.time));

type Book = Record<string, { name: string; first: string; ours?: boolean }>;
const list = (b: Book, type: string) => Object.entries(b).map(([slug, v]) => ({ slug, name: v.name, type, first: v.first }));
export const promoters = list(la.promoters as Book, 'promoter').sort((a, b) => a.name.localeCompare(b.name));
export const venues = list(la.venues as Book, 'venue').sort((a, b) => a.name.localeCompare(b.name));
/** Promoters and venues Will likes ("ours": true in la.json): bold in the weekly names list. */
export const orgOurs = (type: string, slug: string) => !!(type === 'venue' ? la.venues as Book : la.promoters as Book)[slug]?.ours;
export const laArtists = list(la.artists as Book, 'artist');

export const refsOf = (e: LaEv): Ref[] => [...(e.lineup || []), ...(e.on_list || []), ...(e.promoters || [])];
export const eventsFor = (type: string, slug: string) => allEvents.filter((e) =>
  type === 'venue' ? e.venue_slug === slug : refsOf(e).some((x) => x.type === type && x.slug === slug));

// "Today" is the LA show night, not the UTC date: a show stays upcoming through its night
// and only moves to past at 6am LA time the next morning (late shows run to 2–4am).
// The site is static, so deploy.yml rebuilds it every morning just after that cutoff.
const laDay = (d: Date) => d.toLocaleDateString('en-CA', { timeZone: 'America/Los_Angeles' });
export const today = laDay(new Date(Date.now() - 6 * 3600 * 1000));
/** "TONIGHT" for a show on tonight's date, otherwise its short day ("FRI 12.11"). */
export const isTonight = (e: { date: string }) => e.date === today;
export const split = (es: LaEv[]) => ({ next: es.filter((e) => e.date >= today), past: es.filter((e) => e.date < today).reverse() });

/** Split a show title into text and linked names: "Drumcode: [Adam Beyer], [Dreya V]". */
export function segments(e: LaEv, url: (r: Ref) => string) {
  const refs = [...(e.lineup || []), ...(e.on_list || [])];
  const marks: { at: number; end: number; href: string }[] = [];
  const low = e.title.toLowerCase();
  const tried = new Set<string>();
  for (const r of refs.sort((a, b) => (b.as || b.name).length - (a.as || a.name).length)) {
    for (const n of [r.as, r.name].filter(Boolean) as string[]) {
      const k = n.toLowerCase();
      if (tried.has(k + r.slug)) continue; tried.add(k + r.slug);
      let i = low.indexOf(k);
      while (i >= 0) {
        const end = i + k.length;
        const word = (c: string | undefined) => !!c && /[\p{L}\p{N}]/u.test(c);
        if (!word(low[i - 1]) && !word(low[end]) && !marks.some((m) => i < m.end && end > m.at)) { marks.push({ at: i, end, href: url(r) }); break; }
        i = low.indexOf(k, i + 1);
      }
    }
  }
  marks.sort((a, b) => a.at - b.at);
  const out: { text: string; href?: string }[] = [];
  let pos = 0;
  for (const m of marks) {
    if (m.at > pos) out.push({ text: e.title.slice(pos, m.at) });
    out.push({ text: e.title.slice(m.at, m.end), href: m.href });
    pos = m.end;
  }
  if (pos < e.title.length) out.push({ text: e.title.slice(pos) });
  return out;
}

const slug = (s: string) => s.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
/** Each show's page: /shows/2026-12-12-bedouin-presents-saga/ */
export const showId = (e: LaEv) => `${e.date}-${slug(e.title)}`.slice(0, 90).replace(/-$/, '');
export const showUrl = (e: LaEv) => `${import.meta.env.BASE_URL.replace(/\/$/, '')}/shows/${showId(e)}/`;

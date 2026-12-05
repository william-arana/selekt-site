import week from '../data/this-week.json';

export type OnList = { name: string; slug: string; type: string };
export type Ev = {
  date: string; time: string; title: string; venue: string; city: string; tags: string;
  price: string; orgs: string; url: string; on_list: OnList[]; check: string[]; pick: boolean;
};

export const events = week.events as Ev[];
export const picks = events.filter((e) => e.pick);
export const range = { from: week.from, to: week.to, read: week.listings_read };

const DOW = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
const DOW_LONG = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const MON = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];

const d = (iso: string) => { const [y, m, dd] = iso.split('-').map(Number); return new Date(Date.UTC(y, m - 1, dd)); };
export const shortDay = (iso: string) => { const x = d(iso); return `${DOW[x.getUTCDay()]} ${String(x.getUTCMonth() + 1).padStart(2, '0')}.${String(x.getUTCDate()).padStart(2, '0')}`; };
export const longDay = (iso: string) => DOW_LONG[d(iso).getUTCDay()];
export const dotDate = (iso: string) => { const x = d(iso); return `${String(x.getUTCMonth() + 1).padStart(2, '0')}.${String(x.getUTCDate()).padStart(2, '0')}`; };
export const rangeLabel = () => { const a = d(range.from), b = d(range.to); return `${MON[a.getUTCMonth()]} ${a.getUTCDate()} – ${MON[b.getUTCMonth()]} ${b.getUTCDate()}`; };

export function byDay(list: Ev[]) {
  const map = new Map<string, Ev[]>();
  for (const e of list) { if (!map.has(e.date)) map.set(e.date, []); map.get(e.date)!.push(e); }
  return [...map.entries()];
}

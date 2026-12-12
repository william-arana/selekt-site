// On Air radio broadcasts (src/data/on-air.json). Not LA shows: never counted toward LA appearances.
import shows from '../data/on-air.json';

export type Slot = { start: string; artists: string[]; no_link?: boolean };
export type Org = { name: string; slug?: string; type?: string };
export type Show = {
  id: string; title: string; about: string; station: string; channel: string; listen_url: string; ics: string;
  presented_by: Org[]; tags: string[]; source: { name: string; url: string }; end: string; slots: Slot[];
};

const now = Date.now();
// Hidden at build once a broadcast has ended (the daily 6am rebuild clears it).
export const liveShows = (shows as Show[]).filter((s) => Date.parse(s.end) > now);
// Starts are written with a PT offset, so the first 10 characters are the PT date.
export const showDate = (s: Show) => s.slots[0].start.slice(0, 10);
export const onAirDates = [...new Set(liveShows.map(showDate))];

const PT = 'America/Los_Angeles';
export const ptTime = (iso: string) => new Date(iso).toLocaleTimeString('en-US', { timeZone: PT, hour: 'numeric', minute: '2-digit' });

// Feed of the weekly digests. A newsletter tool (Buttondown, Mailchimp...) can send each new item as the Monday email.
import { weeks } from '../../lib/la';
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export function GET() {
  const site = 'https://selektcollection.com';
  const items = weeks.map((w) => {
    const picks = w.events.filter((e) => e.pick);
    const body = (picks.length ? picks : w.events).map((e) => `<li><b>${esc(e.date)}</b> · ${esc(e.title)} @ ${esc(e.venue)}</li>`).join('');
    return `<item><title>LA ${w.from} to ${w.to}: ${picks.length} SLKT picks</title><link>${site}/weeks/${w.id}/</link><guid>${site}/weeks/${w.id}/</guid><pubDate>${new Date(w.from + 'T16:00:00Z').toUTCString()}</pubDate><description>${esc(`<ul>${body}</ul><p><a href="${site}/weeks/${w.id}/">Every show, artist, promoter and venue this week →</a></p>`)}</description></item>`;
  }).join('');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Selekt Collection · This week in LA</title><link>${site}/weeks/</link><description>SLKT's weekly LA picks, read from 19hz.info.</description>${items}</channel></rss>`, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
}

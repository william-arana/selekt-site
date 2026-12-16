// Feed of the weekly digests. A newsletter tool (Buttondown, Mailchimp...) can send each new item as the Monday email.
import { weeks, issueSubject } from '../../lib/la';
import { addressOf } from '../../lib/address';
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
export async function GET() {
  const site = 'https://selektcollection.com';
  const items = (await Promise.all(weeks.map(async (w) => {
    const picks = w.events.filter((e) => e.pick);
    const body = (await Promise.all((picks.length ? picks : w.events).map(async (e) => { const ad = await addressOf(e); return `<li><b>${esc(e.date)}${e.time ? ` · ${esc(e.time)}` : ''}</b> · ${esc(e.title)} @ ${esc(e.venue)}${ad ? `, ${esc(ad)}` : ''}</li>`; }))).join('');
    return `<item><title>${esc(issueSubject(w))}</title><link>${site}/weeks/${w.id}/</link><guid>${site}/weeks/${w.id}/</guid><pubDate>${new Date(w.from + 'T16:00:00Z').toUTCString()}</pubDate><description>${esc(`<ul>${body}</ul><p><a href="${site}/weeks/${w.id}/">Every show, artist, promoter and venue this week →</a></p>`)}</description></item>`;
  }))).join('');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>SLKT Weekly</title><link>${site}/weeks/</link><description>SLKT's weekly LA picks, read from 19hz.info.</description>${items}</channel></rss>`, { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } });
}

// SLKT Weekly signups, on Cloudflare Workers at join.selektcollection.com.
//
//   POST /subscribe     { email }  from the site's "GET THIS EVERY MONDAY" forms
//     1. adds the address to the Resend segment the Monday broadcast goes to
//     2. sends Will's welcome letter
//     3. if this week's issue already went out on Monday, sends that issue a minute later,
//        so a Wednesday signup doesn't wait until next Monday for their first one
//   GET|POST /unsubscribe?e=&t=   signed link in those emails; one tap unsubscribes
//
// Secrets (set by the GitHub workflow): RESEND_API_KEY, RESEND_SEGMENT_ID, UNSUB_SECRET, SENDER_EMAIL
// (Will's address: the letter comes from it and replies go to it; kept out of the public repo).
// The footer's mailing address comes from the site's /email/latest.json (MAILING_ADDRESS secret at deploy).
// Vars in wrangler.toml: SITE, SELF.
// Links in the emails are the real addresses; keep click tracking off in Resend so they stay that way.

const API = 'https://api.resend.com';
const EMAIL_RE = /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[a-z]{2,}$/i;

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const cors = corsHeaders(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    try {
      if (url.pathname === '/subscribe' && req.method === 'POST') return json(await subscribe(req, env, ctx), cors);
      if (url.pathname === '/unsubscribe') return await unsubscribe(url, req, env);
      return new Response('Not found', { status: 404 });
    } catch (err) {
      console.error(err && err.stack || err);
      return json({ ok: false, error: 'Something went wrong on our end. Try again in a minute.' }, cors, 500);
    }
  },
};

function corsHeaders(req, env) {
  const origin = req.headers.get('Origin') || '';
  const site = new URL(env.SITE).origin;
  const ok = origin === site || origin === site.replace('://', '://www.') || /^http:\/\/localhost(:\d+)?$/.test(origin);
  return { 'Access-Control-Allow-Origin': ok ? origin : site, 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type', Vary: 'Origin' };
}
const json = (body, headers, status) => new Response(JSON.stringify(body), { status: status || (body.ok ? 200 : 400), headers: { ...headers, 'Content-Type': 'application/json' } });

async function resend(env, path, method = 'GET', body, extra = {}) {
  const r = await fetch(API + path, { method, headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, 'Content-Type': 'application/json', ...extra }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  return { status: r.status, data };
}

async function readEmail(req) {
  const type = req.headers.get('Content-Type') || '';
  if (type.includes('application/json')) { const b = await req.json().catch(() => ({})); return { email: b.email, trap: b.company }; }
  const f = await req.formData(); return { email: f.get('email'), trap: f.get('company') };
}

const senders = (env) => ({ letter: `Will at Selekt Collection <${env.SENDER_EMAIL}>`, weekly: `SLKT Weekly <weekly@${env.SENDER_EMAIL.split('@')[1]}>`, reply: env.SENDER_EMAIL });

async function subscribe(req, env, ctx) {
  const { email: raw, trap } = await readEmail(req);
  if (trap) return { ok: true, status: 'subscribed' };  // the hidden field only bots fill in
  const email = String(raw || '').trim().toLowerCase();
  if (!EMAIL_RE.test(email) || email.length > 254) return { ok: false, error: 'That email doesn’t look right.' };

  // New, coming back after unsubscribing, or already on the list?
  const got = await resend(env, `/contacts/${encodeURIComponent(email)}`);
  let fresh = false;
  if (got.status === 200 && got.data && got.data.email) {
    if (!got.data.unsubscribed) { await addToSegment(env, email); return { ok: true, status: 'already' }; }
    await resend(env, `/contacts/${encodeURIComponent(email)}`, 'PATCH', { unsubscribed: false });
    fresh = true;
  } else {
    const made = await resend(env, '/contacts', 'POST', { email, unsubscribed: false, segments: [{ id: env.RESEND_SEGMENT_ID }] });
    if (made.status >= 300) throw new Error(`create contact ${made.status}: ${JSON.stringify(made.data)}`);
    fresh = true;
  }
  await addToSegment(env, email);

  const meta = await latest(env);
  const issue = meta && await sentThisWeek(env, meta);
  const unsub = await unsubUrl(env, email);
  const day = new Date().toISOString().slice(0, 10);
  const letter = welcomeLetter(env, { unsub, issue, address: meta && meta.address });
  const sent = await resend(env, '/emails', 'POST', {
    from: senders(env).letter, to: [email], reply_to: senders(env).reply, subject: letter.subject, html: letter.html, text: letter.text,
    headers: listHeaders(unsub),
  }, { 'Idempotency-Key': `welcome-${email}-${day}` });
  if (sent.status >= 300) throw new Error(`welcome ${sent.status}: ${JSON.stringify(sent.data)}`);

  if (issue) {
    const html = (await (await fetch(`${env.SITE}/email/issues/${issue.id}.html`)).text()).replaceAll('{{{RESEND_UNSUBSCRIBE_URL}}}', unsub);
    const r = await resend(env, '/emails', 'POST', {
      from: senders(env).weekly, to: [email], reply_to: senders(env).reply, subject: issue.subject, html,
      scheduled_at: 'in 1 min', headers: listHeaders(unsub),
    }, { 'Idempotency-Key': `catchup-${issue.id}-${email}` });
    if (r.status >= 300) console.error('catch-up issue', r.status, JSON.stringify(r.data));
  }
  return { ok: true, status: 'subscribed', catchup: !!issue };
}

async function addToSegment(env, email) {
  const r = await resend(env, `/contacts/${encodeURIComponent(email)}/segments/${env.RESEND_SEGMENT_ID}`, 'POST');
  if (r.status >= 300 && r.status !== 409 && r.status !== 422) console.error('add to segment', r.status, JSON.stringify(r.data));
}

async function latest(env) {
  const r = await fetch(`${env.SITE}/email/latest.json`, { cf: { cacheTtl: 300 } });
  return r.ok ? r.json() : null;
}
// This week's issue, but only once its Monday broadcast has actually gone out, and only until the week ends.
async function sentThisWeek(env, issue) {
  const today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Los_Angeles' }).format(new Date());
  if (today > issue.to) return null;
  const list = await resend(env, '/broadcasts');
  const sent = (list.data.data || []).some((b) => b.name === `slkt-weekly-${issue.id}` && b.status === 'sent');
  return sent ? issue : null;
}

async function sign(env, email) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(env.UNSUB_SECRET), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const mac = new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(email)));
  return btoa(String.fromCharCode(...mac.slice(0, 18))).replace(/\+/g, '-').replace(/\//g, '_');
}
async function unsubUrl(env, email) {
  return `${env.SELF || 'https://join.selektcollection.com'}/unsubscribe?e=${encodeURIComponent(email)}&t=${await sign(env, email)}`;
}
const listHeaders = (unsub) => ({ 'List-Unsubscribe': `<${unsub}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' });

async function unsubscribe(url, req, env) {
  const email = (url.searchParams.get('e') || '').toLowerCase(), t = url.searchParams.get('t') || '';
  const valid = email && t === await sign(env, email);
  if (valid) await resend(env, `/contacts/${encodeURIComponent(email)}`, 'PATCH', { unsubscribed: true });
  if (req.method === 'POST') return new Response(null, { status: valid ? 200 : 400 });  // mail apps' one-click unsubscribe
  const msg = valid ? ['You’re unsubscribed.', 'No more SLKT Weekly. If that was a mistake, you can sign up again any time on the site.']
                    : ['That link didn’t work.', 'Reply to any SLKT email and we’ll take you off the list by hand.'];
  return new Response(`<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><title>SLKT Weekly</title>
<body style="margin:0;background:#120A0A;color:#EAD2CF;font:16px/1.6 Helvetica,Arial,sans-serif"><div style="max-width:520px;margin:18vh auto 0;padding:0 24px">
<div style="height:6px;background:#8e2a30;margin-bottom:28px"></div><h1 style="color:#fff;font-size:32px;margin:0 0 10px">${msg[0]}</h1><p>${msg[1]}</p>
<p><a href="${env.SITE}/" style="color:#e3a5a9">selektcollection.com</a></p></div>`, { status: valid ? 200 : 400, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}

// Will's welcome letter. Plain and personal: white page, one column, no buttons, signed by him.
export function welcomeLetter(env, { unsub, issue, address: addr }) {
  const site = env.SITE;
  const next = issue
    ? `This week’s issue already went out on Monday, so it’s coming right behind this email. No reason to wait a week for your first one.`
    : `Your first issue lands Monday morning.`;
  const paras = [
    `Hey,`,
    `Thanks for signing up for SLKT Weekly. I’m Will. I run Selekt Collection out of LA.`,
    `Here’s how it works. Every Monday I go through that week’s electronic shows in and around LA and match them against the artists and labels I actually collect and play. What’s left is a short list: the <b>[SLKT] Picks</b>, a few more worth knowing about, and a page for every name on it with their latest releases and 30-second previews, so you can hear them before you buy a ticket.`,
    next,
    `One favor: hit reply and tell me who you’ve had on repeat lately. Replies come straight to me, and it’s how the list grows.`,
    `See you out there,`,
  ];
  const p = (s) => `<p style="margin:0 0 18px">${s}</p>`;
  const address = addr ? `${esc(addr)}<br>` : '';
  const html = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>You’re on the list</title>
<style>html,body{margin:0!important;padding:0!important;background:#ffffff;-webkit-text-size-adjust:100%;text-size-adjust:100%}img{max-width:100%;height:auto}</style></head>
<body style="margin:0;padding:0;background:#ffffff" bgcolor="#ffffff"><table width="100%" cellpadding="0" cellspacing="0" bgcolor="#ffffff"><tr><td style="padding:28px 0 0">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto"><tr><td style="padding:0 24px;font:17px/1.6 Helvetica,Arial,sans-serif;color:#1a1a1a">
${paras.map(p).join('\n')}
<p style="margin:0 0 4px">Will</p><p style="margin:0 0 32px;color:#6b5a59;font-size:15px">Selekt Collection · <a href="${site}/?ref=slkt-welcome" style="color:#8e2a30">selektcollection.com</a></p>
<p style="margin:0 0 32px;font-size:15px;color:#6b5a59">P.S. This week’s list is always up at <a href="${site}/this-week/?ref=slkt-welcome" style="color:#8e2a30">selektcollection.com/this-week</a>.</p>
</td></tr></table></td></tr>
<tr><td style="padding:0;font-size:0;line-height:0"><img src="${site}/email/slkt-banner.gif" width="600" alt="Selekt Collection" style="display:block;width:100%;max-width:600px;height:auto;border:0;margin:0 auto"></td></tr>
<tr><td align="center" style="padding:18px 24px 30px;font:12px/1.8 monospace;color:#6b5a59">
SELEKT COLLECTION · <a href="${site}/?ref=slkt-welcome" style="color:#8e2a30">selektcollection.com</a><br>${address}<a href="${unsub}" style="color:#6b5a59">Unsubscribe</a>
</td></tr></table></body></html>`;
  const text = [...paras.map((s) => s.replace(/<[^>]+>/g, '')), 'Will', `Selekt Collection · ${site}`, '', `This week’s list: ${site}/this-week/`, '', addr || '', `Unsubscribe: ${unsub}`].join('\n\n').replace(/\n{3,}/g, '\n\n');
  return { subject: 'You’re on the list', html, text };
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

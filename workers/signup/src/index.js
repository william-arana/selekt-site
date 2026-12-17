// SLKT signups, follows and alerts, on Cloudflare Workers at join.selektcollection.com.
//
// Two separate subscriptions, each with its own off switch:
//   - SLKT Weekly: the Monday issue, a Resend broadcast to the segment RESEND_SEGMENT_ID.
//     Off = Resend's own unsubscribe link in the issue (or /unsubscribe here).
//   - Alerts: one email per person per week listing the artists, labels, promoters and venues
//     they follow that are on that week's LA list. Off = "Turn off alerts" in any alert.
//
// Follows live in Workers KV (binding FOLLOWS), one record per person:
//   u:<email> -> { email, follows: [{type, slug, name}], alerts, features, created, updated }
//   sent:<week>:<email> -> 1   (that week's alert already went out)
//
// Endpoints (all JSON in and out unless noted):
//   POST /subscribe   { email, weekly?, alerts?, features? }   site signup forms
//   POST /follow      { email, type, slug, name, t? }          follow buttons; new emails also join the weekly
//   POST /unfollow    { email, t, type, slug }
//   POST /me          { email, t }                              who you follow (t from a follow, or the emailed link)
//   POST /settings    { email, t, alerts?, weekly? }            weekly needs the emailed-link token
//   POST /manage-link { email }                                 emails a 6-digit code (and a link), only when asked
//   POST /code-check  { email, code }                          right code: links the browser that typed it
//   GET|POST /unsubscribe?e=&t=     stop the weekly (signed link)
//   GET|POST /alerts-off?e=&t=      stop alerts (signed link, also List-Unsubscribe on alerts)
//   POST /run-alerts  { week, dry? }  Authorization: Bearer <run key>   called by the Monday workflow
//
// Tokens are HMACs of the email with UNSUB_SECRET, with a different prefix per power:
//   f: returned to the browser that typed the email: follow/unfollow, list, alerts on/off
//   m: given only to someone who can read the inbox (the emailed link or code): everything, including the weekly on/off
//   (none): weekly unsubscribe links; a: alerts-off links; run-alerts: the Monday run key
//
// Secrets: RESEND_API_KEY, RESEND_SEGMENT_ID, UNSUB_SECRET, SENDER_EMAIL. Vars: SITE, SELF, WEEKS_RAW.
// Links in the emails are the real addresses; keep click tracking off in Resend so they stay that way.

const API = 'https://api.resend.com';
const EMAIL_RE = /^[^\s@<>()",;:]+@[^\s@<>()",;:]+\.[a-z]{2,}$/i;
const TYPES = ['artist', 'label', 'promoter', 'venue'];
const SLUG_RE = /^[a-z0-9][a-z0-9-]{0,100}$/;
const DIR = { artist: 'artists', label: 'labels', promoter: 'promoters', venue: 'venues' };

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const cors = corsHeaders(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
    try {
      const p = url.pathname;
      if (req.method === 'POST' && ROUTES[p]) return json(await ROUTES[p](await body(req), env, req), cors);
      if (p === '/unsubscribe') return await unsubscribe(url, req, env);
      if (p === '/alerts-off') return await alertsOff(url, req, env);
      return new Response('Not found', { status: 404 });
    } catch (err) {
      console.error(err && err.stack || err);
      return json({ ok: false, error: 'Something went wrong on our end. Try again in a minute.' }, cors, 500);
    }
  },
};

const ROUTES = {
  '/subscribe': subscribe, '/follow': follow, '/unfollow': unfollow, '/me': me,
  '/settings': settings, '/manage-link': manageLink, '/code-check': codeCheck, '/run-alerts': runAlertsRoute,
};

function corsHeaders(req, env) {
  const origin = req.headers.get('Origin') || '';
  const site = new URL(env.SITE).origin;
  const ok = origin === site || origin === site.replace('://', '://www.') || /^http:\/\/localhost(:\d+)?$/.test(origin);
  return { 'Access-Control-Allow-Origin': ok ? origin : site, 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type, Authorization', Vary: 'Origin' };
}
const json = (b, headers, status) => new Response(JSON.stringify(b), { status: status || (b.ok ? 200 : 400), headers: { ...headers, 'Content-Type': 'application/json' } });

async function body(req) {
  const type = req.headers.get('Content-Type') || '';
  const b = type.includes('application/json') ? await req.json().catch(() => ({})) : Object.fromEntries(await req.formData());
  b._auth = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  return b;
}
const cleanEmail = (raw) => { const e = String(raw || '').trim().toLowerCase(); return EMAIL_RE.test(e) && e.length <= 254 ? e : null; };
const BAD_EMAIL = { ok: false, error: 'That email doesn’t look right.' };
const BAD_TOKEN = { ok: false, error: 'This browser isn’t linked to that email. Go to Your follows.', relink: true };

// Resend, with a short wait and retry when it rate-limits us
async function resend(env, path, method = 'GET', payload, extra = {}) {
  for (let i = 0; i < 4; i++) {
    const r = await fetch(API + path, { method, headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, 'Content-Type': 'application/json', ...extra }, body: payload ? JSON.stringify(payload) : undefined });
    if (r.status === 429 && i < 3) { await new Promise((ok) => setTimeout(ok, 600 * (i + 1))); continue; }
    return { status: r.status, data: await r.json().catch(() => ({})) };
  }
}

const senders = (env) => {
  const d = env.SENDER_EMAIL.split('@')[1];
  return { letter: `Will at Selekt Collection <${env.SENDER_EMAIL}>`, weekly: `SLKT Weekly <weekly@${d}>`, alerts: `SLKT Alerts <alerts@${d}>`, reply: env.SENDER_EMAIL };
};

// ---- tokens ----
async function hmac(env, msg) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(env.UNSUB_SECRET), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const mac = new Uint8Array(await crypto.subtle.sign('HMAC', key, new TextEncoder().encode(msg)));
  return btoa(String.fromCharCode(...mac.slice(0, 18))).replace(/\+/g, '-').replace(/\//g, '_');
}
const sign = (env, email) => hmac(env, email);              // weekly unsubscribe links (unchanged from before)
const ftok = (env, email) => hmac(env, 'f:' + email);
const mtok = (env, email) => hmac(env, 'm:' + email);
const atok = (env, email) => hmac(env, 'a:' + email);
export const runKey = (env) => hmac(env, 'run-alerts');
async function power(env, email, t) {   // 'manage' | 'browser' | null
  if (!t) return null;
  if (t === await mtok(env, email)) return 'manage';
  if (t === await ftok(env, email)) return 'browser';
  return null;
}
const self = (env) => env.SELF || 'https://join.selektcollection.com';
const unsubUrl = async (env, e) => `${self(env)}/unsubscribe?e=${encodeURIComponent(e)}&t=${await sign(env, e)}`;
const alertsOffUrl = async (env, e) => `${self(env)}/alerts-off?e=${encodeURIComponent(e)}&t=${await atok(env, e)}`;
const manageUrl = async (env, e) => `${env.SITE}/following/?e=${encodeURIComponent(e)}&m=${await mtok(env, e)}`;
const listHeaders = (u) => ({ 'List-Unsubscribe': `<${u}>`, 'List-Unsubscribe-Post': 'List-Unsubscribe=One-Click' });

// ---- follow records ----
const getUser = async (env, email) => (await env.FOLLOWS.get('u:' + email, 'json')) || null;
async function putUser(env, u) { u.updated = new Date().toISOString(); await env.FOLLOWS.put('u:' + u.email, JSON.stringify(u)); }
const newUser = (email) => ({ email, follows: [], alerts: true, features: false, created: new Date().toISOString() });
const publicUser = (u, weekly) => ({ follows: u.follows, alerts: u.alerts !== false, features: !!u.features, ...(weekly === undefined ? {} : { weekly }) });

// ---- Resend contact + weekly segment ----
// Returns { fresh, existed }: fresh when this person is new to the list or coming back after
// unsubscribing; existed when Resend already had them (e.g. subscribed before follows existed).
async function ensureContact(env, email, wantWeekly) {
  const got = await resend(env, `/contacts/${encodeURIComponent(email)}`);
  if (got.status === 200 && got.data && got.data.email) {
    if (got.data.unsubscribed && wantWeekly === true) {
      await resend(env, `/contacts/${encodeURIComponent(email)}`, 'PATCH', { unsubscribed: false });
      await addToSegment(env, email); return { fresh: true, existed: true };
    }
    if (wantWeekly === true && !got.data.unsubscribed) await addToSegment(env, email);
    return { fresh: false, existed: true };
  }
  const made = await resend(env, '/contacts', 'POST', { email, unsubscribed: false, ...(wantWeekly ? { segments: [{ id: env.RESEND_SEGMENT_ID }] } : {}) });
  if (made.status >= 300) throw new Error(`create contact ${made.status}: ${JSON.stringify(made.data)}`);
  if (wantWeekly) await addToSegment(env, email);
  return { fresh: true, existed: false };
}
async function addToSegment(env, email) {
  const r = await resend(env, `/contacts/${encodeURIComponent(email)}/segments/${env.RESEND_SEGMENT_ID}`, 'POST');
  if (r.status >= 300 && r.status !== 409 && r.status !== 422) console.error('add to segment', r.status, JSON.stringify(r.data));
}
async function weeklyOn(env, email) {
  const got = await resend(env, `/contacts/${encodeURIComponent(email)}`);
  return got.status === 200 && got.data && got.data.email ? !got.data.unsubscribed : false;
}

// ---- welcome letter + this week's issue for new people ----
async function welcome(env, email, { weekly, followed }) {
  const meta = await latest(env);
  const issue = weekly && meta && await sentThisWeek(env, meta);
  const unsub = await unsubUrl(env, email);
  const day = new Date().toISOString().slice(0, 10);
  const letter = welcomeLetter(env, { unsub, issue, weekly, followed, manage: await manageUrl(env, email), address: meta && meta.address });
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
  return !!issue;
}
async function latest(env) {
  const r = await fetch(`${env.SITE}/email/latest.json`, { cf: { cacheTtl: 300 } });
  return r.ok ? r.json() : null;
}
async function sentThisWeek(env, issue) {   // this week's issue, once its Monday broadcast went out, until the week ends
  if (laToday() > issue.to) return null;
  const list = await resend(env, '/broadcasts');
  const sent = ((list && list.data && list.data.data) || []).some((b) => b.name === `slkt-weekly-${issue.id}` && b.status === 'sent');
  return sent ? issue : null;
}
const laToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Los_Angeles' }).format(new Date());

// ---- routes ----
async function subscribe(b, env) {
  if (b.xq_hp) return { ok: true, status: 'subscribed' };   // the hidden field only bots fill in
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const wantWeekly = b.weekly !== false && b.weekly !== 'false';
  let u = await getUser(env, email);
  const known = !!u;
  u = u || newUser(email);
  if (b.alerts !== undefined) u.alerts = b.alerts !== false && b.alerts !== 'false';
  if (b.features !== undefined) u.features = b.features === true || b.features === 'true';
  await putUser(env, u);
  const { fresh, existed } = await ensureContact(env, email, wantWeekly);
  const isNew = !known && !existed;
  let catchup = false;
  if (fresh || isNew) catchup = await welcome(env, email, { weekly: wantWeekly, followed: u.follows });
  if (isNew) return { ok: true, status: 'subscribed', catchup, email, linked: true, token: await ftok(env, email), ...publicUser(u) };
  return { ok: true, status: 'already', email, linked: false };   // existing email: no token without the emailed link
}

const cleanFollow = (b) => {
  const type = String(b.type || ''), slug = String(b.slug || '').toLowerCase();
  if (!TYPES.includes(type) || !SLUG_RE.test(slug)) return null;
  return { type, slug, name: String(b.name || slug).slice(0, 120) };
};

async function follow(b, env) {
  if (b.xq_hp) return { ok: true, status: 'following' };
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const f = cleanFollow(b); if (!f) return { ok: false, error: 'Can’t follow that.' };
  let u = await getUser(env, email);
  const known = !!u;
  // Anyone can add a follow to an address (like any signup form); only the browser that holds the
  // token, or the emailed link, can see or remove them.
  u = u || newUser(email);
  if (!u.follows.some((x) => x.type === f.type && x.slug === f.slug)) u.follows.push(f);
  if (u.follows.length > 500) u.follows = u.follows.slice(-500);
  await putUser(env, u);
  let catchup = false;
  const existed = known || (await resend(env, `/contacts/${encodeURIComponent(email)}`)).status === 200;
  if (!existed) {
    await ensureContact(env, email, true);   // new emails also get the weekly (one unsubscribe away)
    catchup = await welcome(env, email, { weekly: true, followed: u.follows });
  } else if (!await power(env, email, b.t)) {
    // An email that already has follows, typed into a new browser: the follow is saved, nothing is
    // emailed, and this browser stays unlinked (so nobody can read someone else's follows). To link it,
    // they ask for the link on selektcollection.com/following (POST /manage-link).
    return { ok: true, status: 'following', linked: false, email };
  }
  return { ok: true, status: 'following', linked: true, isNew: !existed, catchup, email, token: await ftok(env, email), ...publicUser(u) };
}

async function unfollow(b, env) {
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  if (!await power(env, email, b.t)) return BAD_TOKEN;
  const f = cleanFollow(b); if (!f) return { ok: false, error: 'Can’t unfollow that.' };
  const u = await getUser(env, email); if (!u) return { ok: true, follows: [] };
  u.follows = u.follows.filter((x) => !(x.type === f.type && x.slug === f.slug));
  await putUser(env, u);
  return { ok: true, ...publicUser(u) };
}

async function me(b, env) {
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const pw = await power(env, email, b.t); if (!pw) return BAD_TOKEN;
  const u = (await getUser(env, email)) || newUser(email);
  return { ok: true, email, token: await ftok(env, email), manage: pw === 'manage', ...publicUser(u, pw === 'manage' ? await weeklyOn(env, email) : undefined) };
}

async function settings(b, env) {
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const pw = await power(env, email, b.t); if (!pw) return BAD_TOKEN;
  const u = (await getUser(env, email)) || newUser(email);
  if (b.alerts !== undefined) u.alerts = b.alerts === true || b.alerts === 'true';
  if (b.features !== undefined) u.features = b.features === true || b.features === 'true';
  await putUser(env, u);
  let weekly;
  if (b.weekly !== undefined) {
    if (pw !== 'manage') return { ok: false, error: 'Link this device on Your follows to change the weekly email.', relink: true };
    weekly = b.weekly === true || b.weekly === 'true';
    if (weekly) await ensureContact(env, email, true);
    else await resend(env, `/contacts/${encodeURIComponent(email)}`, 'PATCH', { unsubscribed: true });
  }
  return { ok: true, ...publicUser(u, weekly) };
}

// Emails a 6-digit code (and the link, for anyone who'd rather tap). The code works in the app or
// browser that asked, which matters for the home-screen app: links open in Safari instead.
async function manageLink(b, env) {
  if (b.xq_hp) return { ok: true };
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const c = await codes(env, email, { op: 'issue' });
  if (c.limited) return { ok: false, error: 'That’s a lot of codes. Try again later, or use the link in one of the emails.' };
  if (c.recent) return { ok: true, sent: true, recent: true };   // sent seconds ago and still good
  const u = await getUser(env, email);
  const contact = u ? null : await resend(env, `/contacts/${encodeURIComponent(email)}`);
  // Same answer either way, so the form can't be used to find out who is on the list.
  if (u || (contact && contact.status === 200 && contact.data && contact.data.email)) {
    const link = await manageUrl(env, email);
    const r = await resend(env, '/emails', 'POST', {
      from: senders(env).alerts, to: [email], reply_to: senders(env).reply, subject: `${c.code} is your SLKT code`,
      html: simpleEmail(env, ['Your code for Selekt Collection:',
        `<span style="font:bold 34px/1.2 monospace;letter-spacing:.14em;color:#8E2A30">${c.code}</span>`,
        'Type it on the Your follows page where you asked for it. It works for 10 minutes and links that device, so you can see and change who you follow.',
        `Or skip the code and <a href="${link}" style="color:#8E2A30;font-weight:700">open your follows in your browser →</a>`,
        'If you didn’t ask for this, you can ignore it. Don’t share the code with anyone.']),
      text: `Your SLKT code: ${c.code}\n\nType it on the Your follows page where you asked for it. It works for 10 minutes.\n\nOr open your follows on this device: ${link}\n\nIf you didn’t ask for this, you can ignore it.`,
    });
    if (r.status >= 300) throw new Error(`code email ${r.status}: ${JSON.stringify(r.data)}`);
  }
  return { ok: true, sent: true };
}

// The code proves they can read that inbox, so it gives the same power as the emailed link.
async function codeCheck(b, env) {
  const email = cleanEmail(b.email); if (!email) return BAD_EMAIL;
  const code = String(b.code || '').replace(/\D/g, '');
  if (code.length !== 6) return { ok: false, error: 'The code is 6 digits.' };
  const c = await codes(env, email, { op: 'check', code });
  if (c.result !== 'ok') return { ok: false, gone: c.result === 'gone', error: c.result === 'gone' ? 'That code has run out. Get a new one.' : 'That’s not the code. Check the newest email.' };
  const u = (await getUser(env, email)) || newUser(email);
  return { ok: true, email, token: await ftok(env, email), mt: await mtok(env, email), manage: true, ...publicUser(u, await weeklyOn(env, email)) };
}

const codes = async (env, email, msg) => (await env.CODES.get(env.CODES.idFromName(email)).fetch('https://codes/', { method: 'POST', body: JSON.stringify(msg) })).json();

// One per email. A Durable Object handles one request at a time, so the try limit can't be raced
// the way a KV counter could. Keep the only awaits here on storage: that's what makes it one at a time.
const CODE_LIFE = 10 * 60e3, CODE_TRIES = 5, RESEND_WAIT = 30e3, HOUR = 3600e3, PER_HOUR = 5, PER_DAY = 10;
export class Codes {
  constructor(state) { this.store = state.storage; }
  async fetch(req) {
    const m = await req.json(), now = Date.now();
    return Response.json(m.op === 'issue' ? await this.issue(now) : await this.check(String(m.code), now));
  }
  async issue(now) {
    const r = (await this.store.get('r')) || { sent: [] };
    r.sent = r.sent.filter((t) => now - t < 24 * HOUR);
    if (r.code && r.tries < CODE_TRIES && now - r.sent[r.sent.length - 1] < RESEND_WAIT) return { recent: true };
    if (r.sent.length >= PER_DAY || r.sent.filter((t) => now - t < HOUR).length >= PER_HOUR) return { limited: true };
    r.code = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1e6).padStart(6, '0');
    r.exp = now + CODE_LIFE; r.tries = 0; r.sent.push(now);
    await this.store.put('r', r);
    await this.store.setAlarm(now + 25 * HOUR);
    return { code: r.code };
  }
  async check(code, now) {
    const r = await this.store.get('r');
    if (!r || !r.code || now > r.exp || r.tries >= CODE_TRIES) return { result: 'gone' };
    r.tries++;
    const good = r.code === code;
    if (good) r.code = null;   // one use
    await this.store.put('r', r);
    return { result: good ? 'ok' : r.tries >= CODE_TRIES ? 'gone' : 'wrong' };
  }
  async alarm() { await this.store.deleteAll(); }
}

// ---- signed one-click pages ----
function page(env, title, text, status = 200) {
  return new Response(`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${esc(title)} · SLKT</title>
<body style="margin:0;background:#F4ECEA;color:#1A1A1A;font:17px/1.6 Helvetica,Arial,sans-serif"><main style="max-width:480px;margin:14vh auto 0;padding:28px 24px 30px;background:#fff;border-top:6px solid #8E2A30">
<h1 style="font-size:26px;margin:0 0 10px">${esc(title)}</h1><p style="margin:0 0 18px;color:#3A2A29">${text}</p>
<p style="margin:0"><a href="${env.SITE}/" style="color:#8E2A30">← Back to selektcollection.com</a></p></main></body></html>`, { status, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
}
async function unsubscribe(url, req, env) {
  const email = (url.searchParams.get('e') || '').toLowerCase(), t = url.searchParams.get('t') || '';
  const valid = email && t === await sign(env, email);
  if (valid) await resend(env, `/contacts/${encodeURIComponent(email)}`, 'PATCH', { unsubscribed: true });
  if (req.method === 'POST') return new Response(null, { status: valid ? 200 : 400 });
  return valid
    ? page(env, 'You’re unsubscribed', `No more SLKT Weekly. Alerts for artists you follow are separate: <a href="${await manageUrl(env, email)}" style="color:#8E2A30">manage them here</a>.`)
    : page(env, 'That link didn’t work', 'Reply to any SLKT email and we’ll take you off the list by hand.', 400);
}
async function alertsOff(url, req, env) {
  const email = (url.searchParams.get('e') || '').toLowerCase(), t = url.searchParams.get('t') || '';
  const valid = email && t === await atok(env, email);
  if (valid) { const u = (await getUser(env, email)) || newUser(email); u.alerts = false; await putUser(env, u); }
  if (req.method === 'POST') return new Response(null, { status: valid ? 200 : 400 });
  return valid
    ? page(env, 'Alerts are off', `You won’t get emails about artists and labels you follow. Your follows are kept: <a href="${await manageUrl(env, email)}" style="color:#8E2A30">turn alerts back on</a>.`)
    : page(env, 'That link didn’t work', 'Reply to any SLKT email and we’ll turn alerts off by hand.', 400);
}

// ---- Monday alerts ----
async function runAlertsRoute(b, env) {
  if (!b._auth || b._auth !== await runKey(env)) return { ok: false, error: 'not allowed' };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(b.week || '')) return { ok: false, error: 'week id needed' };
  return runAlerts(env, b.week, b.dry === true || b.dry === 'true');
}

// Which follow keys ("type:slug") an event matches
export function eventKeys(e) {
  const k = new Set();
  for (const r of [...(e.on_list || []), ...(e.lineup || []), ...(e.promoters || [])]) if (r && r.slug && TYPES.includes(r.type)) k.add(`${r.type}:${r.slug}`);
  if (e.venue_slug) k.add(`venue:${e.venue_slug}`);
  return k;
}

export async function runAlerts(env, week, dry) {
  const r = await fetch(`${env.WEEKS_RAW}/${week}.json`, { cf: { cacheTtl: 0 } });
  if (!r.ok) return { ok: false, error: `week ${week} not found (${r.status})` };
  const w = await r.json();
  const today = laToday();
  const events = (w.events || []).filter((e) => e.date >= (dry ? w.from : today)).map((e) => ({ e, keys: eventKeys(e) }));
  const meta = await latest(env);
  const out = [], skipped = { off: 0, nothing: 0, already: 0 };
  let cursor;
  do {
    const list = await env.FOLLOWS.list({ prefix: 'u:', cursor });
    for (const k of list.keys) {
      const u = await env.FOLLOWS.get(k.name, 'json'); if (!u) continue;
      if (u.alerts === false) { skipped.off++; continue; }
      const mine = new Map(u.follows.map((f) => [`${f.type}:${f.slug}`, f]));
      const hits = events.map(({ e, keys }) => ({ e, who: [...keys].filter((x) => mine.has(x)).map((x) => mine.get(x)) })).filter((h) => h.who.length);
      if (!hits.length) { skipped.nothing++; continue; }
      if (!dry && await env.FOLLOWS.get(`sent:${week}:${u.email}`)) { skipped.already++; continue; }
      out.push({ u, hits });
    }
    cursor = list.list_complete ? null : list.cursor;
  } while (cursor);

  if (dry) return { ok: true, dry: true, week, would_send: out.map(({ u, hits }) => ({ email: u.email, shows: hits.map((h) => h.e.title), follows: [...new Set(hits.flatMap((h) => h.who.map((f) => f.name)))] })), skipped };

  let sent = 0;
  for (let i = 0; i < out.length; i += 100) {
    const batch = [];
    for (const { u, hits } of out.slice(i, i + 100)) {
      const off = await alertsOffUrl(env, u.email);
      const m = alertEmail(env, { week: w, hits, manage: await manageUrl(env, u.email), off, address: meta && meta.address });
      batch.push({ from: senders(env).alerts, to: [u.email], reply_to: senders(env).reply, subject: m.subject, html: m.html, text: m.text, headers: listHeaders(off) });
    }
    const res = await resend(env, '/emails/batch', 'POST', batch, { 'Idempotency-Key': `alerts-${week}-${i}` });
    if (res.status >= 300) return { ok: false, error: `batch ${res.status}: ${JSON.stringify(res.data)}`, sent };
    for (const { u } of out.slice(i, i + 100)) await env.FOLLOWS.put(`sent:${week}:${u.email}`, '1', { expirationTtl: 60 * 60 * 24 * 30 });
    sent += batch.length;
  }
  return { ok: true, week, sent, skipped };
}

// ---- emails ----
const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const DAYS = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'];
const dayDot = (iso) => { const d = new Date(iso + 'T12:00:00Z'); return `${DAYS[d.getUTCDay()]} ${iso.slice(5, 7)}.${iso.slice(8, 10)}`; };
const weekDates = (w) => { const [, m1, d1] = w.from.split('-').map(Number), [, m2, d2] = w.to.split('-').map(Number); return m1 === m2 ? `${MON[m1 - 1]} ${d1}–${d2}` : `${MON[m1 - 1]} ${d1} – ${MON[m2 - 1]} ${d2}`; };
const tag = (u, ref) => `${u}${u.includes('?') ? '&' : '?'}ref=${ref}`;
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

function shell(env, title, inner, foot) {
  const site = env.SITE;
  return `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light"><title>${esc(title)}</title>
<style>html,body{margin:0!important;padding:0!important;background:#F4ECEA;-webkit-text-size-adjust:100%;text-size-adjust:100%}img{max-width:100%;height:auto}</style></head>
<body style="margin:0;padding:0;background:#F4ECEA" bgcolor="#F4ECEA"><table width="100%" cellpadding="0" cellspacing="0" bgcolor="#F4ECEA" style="font-family:Helvetica,Arial,sans-serif"><tr><td>
<table width="100%" cellpadding="0" cellspacing="0" bgcolor="#FFFFFF" style="max-width:600px;margin:0 auto;border-top:6px solid #8e2a30;table-layout:fixed">
${inner}
<tr><td style="padding:8px 0 0;font-size:0;line-height:0"><img src="${site}/email/slkt-footer-v2.gif" width="600" alt="Selekt Collection" style="display:block;width:100%;max-width:600px;height:auto;border:0"></td></tr>
<tr><td align="center" style="padding:18px 28px 30px;color:#7A6664;font:12px/1.8 monospace">${foot}</td></tr>
</table></td></tr></table></body></html>`;
}

export function alertEmail(env, { week: w, hits, manage, off, address }) {
  const site = env.SITE;
  const names = [...new Set(hits.flatMap((h) => h.who.map((f) => f.name)))];
  const subject = names.length === 1
    ? `[SLKT] ${names[0]} plays LA ${dayDot(hits[0].e.date).replace(/^(\w+) (\d\d)\.(\d\d)$/, (_, d, m, dd) => `${d[0]}${d.slice(1).toLowerCase()} ${MON[+m - 1]} ${+dd}`)}`
    : `[SLKT] ${names.length} you follow are in LA this week`;
  const L = 'color:#8E2A30';
  const cards = hits.map(({ e, who }) => {
    const venue = e.venue_slug ? `<a href="${tag(`${site}/venues/${e.venue_slug}/`, 'slkt-alert')}" style="color:#3A2A29">${esc(e.venue)}</a>` : esc(e.venue);
    const yours = who.map((f) => `<a href="${tag(`${site}/${DIR[f.type]}/${f.slug}/`, 'slkt-alert')}" style="${L};font-weight:700">${esc(f.name)}</a>`).join(', ');
    return `<tr><td style="padding:12px 0;border-bottom:1px solid #EADBD8">
<div style="font:12px monospace;${L}">${dayDot(e.date)}${e.time ? ' · ' + esc(e.time) : ''}</div>
<div style="font-size:18px;font-weight:800;color:#1A1A1A;margin:2px 0"><a href="${esc(e.url)}" style="color:#1A1A1A;text-decoration:none">${esc(e.title)}</a></div>
<div style="font-size:13px;color:#3A2A29">${venue}, ${esc(e.city)}${e.orgs ? ' · ' + esc(e.orgs) : ''}</div>
<div style="font-size:13px;color:#3A2A29">${esc(e.tags)}${e.price ? ' · ' + esc(e.price) : ''}</div>
<div style="font-size:13px;margin-top:4px;color:#3A2A29">You follow: ${yours}</div>
<div style="margin-top:6px"><a href="${esc(e.url)}" style="font:12px monospace;${L}">TICKETS →</a></div></td></tr>`;
  }).join('');
  const inner = `<tr><td style="padding:28px 28px 8px">
<div style="font:12px monospace;letter-spacing:.1em;${L}">SLKT ALERTS · ${esc(weekDates(w).toUpperCase())}</div>
<div style="font-size:34px;font-weight:900;letter-spacing:-.02em;color:#1A1A1A;line-height:1.05;margin-top:6px">${names.length === 1 ? `${esc(names[0])} is in LA this week` : 'In LA this week, from your follows'}</div>
<div style="font:13px monospace;color:#7A6664;margin-top:10px">From the artists, labels, promoters and venues you follow.</div></td></tr>
<tr><td style="padding:8px 28px 16px"><table width="100%" cellpadding="0" cellspacing="0">${cards}</table>
<div style="font-size:14px;margin-top:16px;color:#3A2A29">The whole week: <a href="${tag(`${site}/weeks/${w.id || w.from}/`, 'slkt-alert')}" style="${L}">SLKT Weekly ${esc(weekDates(w))}</a></div></td></tr>`;
  const foot = `<a href="${manage}" style="${L}">Who you follow</a> · <a href="${off}" style="color:#7A6664">Turn off alerts</a>${address ? `<br>${esc(address)}` : ''}`;
  const text = [`SLKT Alerts · ${weekDates(w)}`, '', ...hits.flatMap(({ e, who }) => [`${dayDot(e.date)} ${e.time || ''} — ${e.title}`, `  ${e.venue}, ${e.city} · ${e.price || ''}`, `  You follow: ${who.map((f) => f.name).join(', ')}`, `  Tickets: ${e.url}`, '']), `Who you follow: ${manage}`, `Turn off alerts: ${off}`].join('\n');
  return { subject, html: shell(env, subject, inner, foot), text };
}

function simpleEmail(env, paras) {
  const inner = `<tr><td style="padding:28px 28px 20px;font:16px/1.6 Helvetica,Arial,sans-serif;color:#1A1A1A">${paras.map((p) => `<p style="margin:0 0 16px">${p}</p>`).join('')}</td></tr>`;
  return shell(env, 'Selekt Collection', inner, `<a href="${tag(env.SITE + '/', 'slkt-email')}" style="color:#8E2A30">selektcollection.com</a>`);
}

// Will's welcome letter. Plain and personal: white page, one column, no buttons, signed by him.
export function welcomeLetter(env, { unsub, issue, weekly = true, followed = [], manage, address: addr }) {
  const site = env.SITE;
  const names = followed.map((f) => f.name);
  const followLine = names.length
    ? `You’re following <b>${esc(names.slice(0, 3).join(', '))}${names.length > 3 ? ` and ${names.length - 3} more` : ''}</b>. When they land on an LA lineup, you’ll get a short alert that week, separate from the issue.`
    : '';
  const next = !weekly ? '' : issue
    ? `This week’s issue already went out on Monday, so it’s coming right behind this email. No reason to wait a week for your first one.`
    : `Your first issue lands Monday morning.`;
  const paras = [
    `Hey,`,
    weekly ? `Thanks for signing up for SLKT Weekly. I’m Will. I run Selekt Collection out of LA.` : `Thanks for following on Selekt Collection. I’m Will. I run it out of LA.`,
    weekly ? `Here’s how it works. Every Monday I go through that week’s electronic shows in and around LA and match them against the artists and labels I actually collect and play. What’s left is a short list: the <b>[SLKT] Picks</b>, a few more worth knowing about, and a page for every name on it with their latest releases and 30-second previews, so you can hear them before you buy a ticket.` : '',
    followLine, next,
    `One favor: hit reply and tell me who you’ve had on repeat lately. Replies come straight to me, and it’s how the list grows.`,
    `See you out there,`,
  ].filter(Boolean);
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
<tr><td style="padding:0;font-size:0;line-height:0"><img src="${site}/email/slkt-footer-v2.gif" width="600" alt="Selekt Collection" style="display:block;width:100%;max-width:600px;height:auto;border:0;margin:0 auto"></td></tr>
<tr><td align="center" style="padding:18px 24px 30px;font:12px/1.8 monospace;color:#6b5a59">
<a href="${site}/?ref=slkt-welcome" style="color:#8e2a30">selektcollection.com</a>${manage ? ` · <a href="${manage}" style="color:#8e2a30">Who you follow</a>` : ''}<br>${address}<a href="${unsub}" style="color:#6b5a59">Unsubscribe</a>
</td></tr></table></body></html>`;
  const text = [...paras.map((s) => s.replace(/<[^>]+>/g, '')), 'Will', `Selekt Collection · ${site}`, '', `This week’s list: ${site}/this-week/`, manage ? `Who you follow: ${manage}` : '', '', addr || '', `Unsubscribe: ${unsub}`].join('\n\n').replace(/\n{3,}/g, '\n\n');
  return { subject: weekly ? 'You’re on the list' : 'You’re following on SLKT', html, text };
}

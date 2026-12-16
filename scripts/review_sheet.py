"""Will's weekly review sheet: selektcollection.com/review/<monday>/ (not linked anywhere, not indexed).

    python3 scripts/review_sheet.py      # writes public/review/<monday>/index.html

One page to go through each week:
  1. reminder to review 19hz
  2. new Deezer previews: already playing on the site; Will can kill any
  3. Apple Music clips that passed the check: nothing plays until Will approves it
  4. shopping list: featured this week, not in his library yet
  5. to do on the site: facts, photos and takes only he can fill in (scripts/todo.py)
Run again outside the Monday job, it keeps the lists already on the sheet and refreshes the to-dos.
"Copy my picks" gives one block of text to paste to Claude, who updates the blocklist / approvals.
Choices are remembered in the browser until he copies them.
"""
import html, json, os, re, subprocess, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import todo

ROOT = Path(__file__).resolve().parent.parent
HZ = 'https://19hz.info/eventlisting_LosAngeles.php'

def load(p, default=None):
    f = ROOT / p
    return json.loads(f.read_text()) if f.exists() else default

def main():
    week = load('src/data/this-week.json')
    out = ROOT / 'public' / 'review' / week['from'] / 'index.html'
    old = out.read_text() if out.exists() else ''
    was = re.search(r'^const D = (.*);$', old, re.M)
    was = json.loads(was.group(1)) if was else {}
    deezer = load('.cache/previews_new.json', was.get('deezer', []))
    apple = load('.cache/apple_candidates.json', was.get('apple', []))
    shop = subprocess.run([sys.executable, str(ROOT / 'scripts/shopping_list.py')], capture_output=True, text=True).stdout
    shop = '\n'.join(l for l in shop.splitlines() if '19hz' not in l).strip()
    kept = re.search(r'<pre id="shop">(.*?)</pre>', old, re.S)
    if kept and not os.environ.get('LIBRARY_SALT'): shop = html.unescape(kept.group(1))  # can't see his library from here
    d1, d2 = date.fromisoformat(week['from']), date.fromisoformat(week['to'])
    span = f"{d1:%b} {d1.day} – {d2:%b} {d2.day}" if d1.month != d2.month else f"{d1:%b} {d1.day}–{d2.day}"
    data = json.dumps({'week': week['from'], 'deezer': deezer, 'apple': apple, 'todo': todo.items()}, ensure_ascii=False).replace('</', '<\\/')
    page = TEMPLATE.replace('__SPAN__', html.escape(span)).replace('__HZ__', HZ).replace('__SHOP__', html.escape(shop)).replace('__DATA__', data)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(f'Review sheet: https://selektcollection.com/review/{week["from"]}/ ({len(deezer)} Deezer, {len(apple)} Apple)')

TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>SLKT review · __SPAN__</title>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@400;700;800&family=IBM+Plex+Mono:wght@400;500&family=Silkscreen&display=swap" rel="stylesheet">
<style>
:root{--ox:#4B1013;--rose:#9A3B40;--ink:#17110F;--text:#2B1F1C;--muted:#5C4A44;--line:#E4DACD;--panel:#EFE7DD}
*{box-sizing:border-box}body{margin:0;background:#F7F3EE;color:var(--text);font-family:'Inter Tight',Arial,sans-serif}
.wrap{max-width:880px;margin:0 auto;padding:32px 20px 140px}
.eb{font-family:Silkscreen,monospace;font-size:13px;color:var(--rose)}
h1{font-size:clamp(34px,6vw,48px);font-weight:800;letter-spacing:-.03em;margin:6px 0 4px;color:var(--ink);line-height:1}
.bar{height:10px;background:var(--ox);margin:16px 0 8px}
h2{font-size:22px;margin:36px 0 4px;color:var(--ink)}
.hint{font:13px/1.5 'IBM Plex Mono',monospace;color:var(--muted);margin:0 0 10px}
.todo{display:flex;gap:12px;align-items:center;background:var(--panel);padding:14px 16px;font-size:17px;font-weight:700;color:var(--ink)}
.todo input{width:22px;height:22px;accent-color:var(--ox)}
.todo a{color:var(--rose)}
ol{list-style:none;margin:0;padding:0}
li{display:grid;grid-template-columns:44px minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:10px 0;border-bottom:1px solid var(--line)}
li b{display:block;color:var(--ink)}li .by{font:12px 'IBM Plex Mono',monospace;color:var(--muted)}
li .by a{color:var(--rose)}.unsure{font:10px 'IBM Plex Mono',monospace;background:#C98A3B;color:#fff;padding:1px 5px;margin-left:6px}
.play{width:40px;height:40px;border-radius:50%;border:0;background:var(--ox);color:#fff;cursor:pointer}
.play.on{background:#EAD2CF;color:var(--ox);box-shadow:inset 0 0 0 2px var(--ox)}
.seg{display:flex;border:1px solid var(--ox)}.seg button{border:0;background:#fff;color:var(--ox);font:500 12px 'IBM Plex Mono',monospace;padding:9px 12px;cursor:pointer;min-width:64px}
.seg button.on{background:var(--ox);color:#fff}
li.kill b{text-decoration:line-through;color:var(--muted)}
.none{font:13px 'IBM Plex Mono',monospace;color:var(--muted);padding:10px 0}
pre{background:#fff;border:1px solid var(--line);padding:16px;font:13px/1.6 'IBM Plex Mono',monospace;white-space:pre-wrap;margin:0}
.copy{background:var(--ink);color:#fff;border:0;font:500 13px 'IBM Plex Mono',monospace;padding:10px 14px;cursor:pointer;margin-top:8px}
.foot{position:fixed;left:0;right:0;bottom:0;background:#000;color:#EAD2CF;padding:12px 20px calc(12px + env(safe-area-inset-bottom));display:flex;gap:12px;align-items:center;justify-content:space-between;border-top:4px solid #8E2A30}
.foot span{font:12px 'IBM Plex Mono',monospace}.foot button{background:#EAD2CF;color:var(--ox);border:0;font:700 14px 'Inter Tight';padding:12px 16px;cursor:pointer}
textarea{position:fixed;left:-9999px}
.notes{margin-top:44px;padding-top:16px;border-top:2px solid var(--line)}.notes h2{font-size:18px;margin:0 0 8px}.notes ul{margin:0;padding-left:18px;font:13px/1.6 'IBM Plex Mono',monospace;color:var(--muted)}.notes li{display:list-item;border:0;padding:3px 0}.notes li b{display:inline;color:var(--ink);font-weight:500}

</style></head><body><div class="wrap">
<div class="eb">SLKT WEEKLY · REVIEW</div>
<h1>__SPAN__</h1>
<div class="bar"></div>

<h2>1. Review 19hz</h2>
<label class="todo"><input type="checkbox" id="hz"> <span>Go through this week’s LA listings on <a href="__HZ__" target="_blank" rel="noopener">19hz ↗</a></span></label>

<h2>2. New Deezer previews</h2>
<p class="hint">Already playing on the site. Listen; kill any that miss (all build, vocal-led, boring).</p>
<ol id="dz"></ol>

<h2>3. Apple Music clips</h2>
<p class="hint">Passed the check. Nothing plays on the site until you approve it.</p>
<ol id="ap"></ol>

<h2>4. Shopping list</h2>
<p class="hint">Featured on the site this week, not in your library yet.</p>
<pre id="shop">__SHOP__</pre>
<button class="copy" id="copyshop" type="button">Copy list</button>

<h2>5. To do on the site</h2>
<p class="hint">Only you can fill these in. Nothing here shows on the public pages. Reply to Claude with the answer and it goes up.</p>
<div id="td"></div>
<section class="notes">
<h2>How this sheet works</h2>
<ul>
<li><b>Shopping list</b> skips tracks already in your library (DJ SANDISK: Jokawild + lqm) and marks <b>“you have another version”</b> when you own a different version. If those notes never show up, the GitHub secret <b>LIBRARY_SALT</b> isn’t working.</li>
<li><b>Added new music?</b> Connect <b>DJ SANDISK/Music/Jokawild</b> and <b>lqm</b> to Claude and say <b>“update my library”</b>.</li>
<li><b>Play order on the site:</b> your own clip (cut 12 s before the drop) → Apple clip you approved → Deezer clip that passed the check → store link only.</li>
<li><b>Your clips:</b> if one lands on the wrong part, tell Claude where the drop is and it gets recut.</li>
<li><b>Deezer</b> previews go live automatically; <b>Kill</b> any here. <b>Apple</b> clips only play once you <b>Approve</b> them.</li>
<li><b>Copy my picks</b> (bottom bar) and paste to Claude to apply your choices. Choices are saved on this device.</li>
</ul>
</section>
</div>
<div class="foot"><span id="sum"></span><button id="picks" type="button">Copy my picks</button></div>
<audio id="au"></audio><textarea id="ta"></textarea>
<script>
const D = __DATA__;
const KEY = 'slkt-review-' + D.week;
let st = {}; try { st = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) {}
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(st)); } catch (e) {} sum(); };
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function row(x, kind) {
  const id = kind + ':' + x.key, a = kind === 'apple' ? x.apple : null;
  const opts = kind === 'deezer' ? [['keep','Keep'],['kill','Kill']] : [['skip','Skip'],['ok','Approve']];
  const v = st[id] || opts[0][0];
  const link = kind === 'deezer' ? `<a href="https://www.deezer.com/track/${esc(x.key)}" target="_blank" rel="noopener">Deezer ↗</a>` : `<a href="${esc(a.url)}" target="_blank" rel="noopener">Apple Music ↗</a>`;
  const sub = kind === 'apple' ? `${esc(x.group)}${x.release ? ' · ' + esc(x.release) : ''} · ` : '';
  return `<li data-id="${esc(id)}" class="${v === 'kill' ? 'kill' : ''}">
    <button class="play" type="button" ${kind === 'deezer' ? `data-dz="${esc(x.key)}"` : `data-src="${esc(a.preview)}"`}>▶</button>
    <div><b>${esc(x.title)}${a && !a.sure ? '<span class="unsure">UNSURE VERSION</span>' : ''}</b><span class="by">${sub}${esc(x.by)} · ${link}</span></div>
    <div class="seg">${opts.map(([k, l]) => `<button type="button" data-v="${k}" class="${v === k ? 'on' : ''}">${l}</button>`).join('')}</div></li>`;
}
document.getElementById('dz').innerHTML = D.deezer.length ? D.deezer.map(x => row(x, 'deezer')).join('') : '<li class="none">Nothing new this week.</li>';
document.getElementById('ap').innerHTML = D.apple.length ? D.apple.map(x => row(x, 'apple')).join('') : '<li class="none">Nothing new this week.</li>';
document.getElementById('td').innerHTML = (D.todo || []).length ? D.todo.map(t => `<label class="todo" style="margin-bottom:8px;font-size:15px;line-height:1.35"><input type="checkbox" data-td="${esc(t)}" ${st['todo:' + t] ? 'checked' : ''}><span>${esc(t)}</span></label>`).join('') : '<p class="none">Nothing to do this week.</p>';
document.addEventListener('change', e => { const t = e.target.dataset.td; if (t) { st['todo:' + t] = e.target.checked; save(); } });
const hz = document.getElementById('hz'); hz.checked = !!st.hz; hz.onchange = () => { st.hz = hz.checked; save(); };
document.addEventListener('click', e => {
  const s = e.target.closest('.seg button');
  if (s) { const li = s.closest('li'); st[li.dataset.id] = s.dataset.v; li.querySelectorAll('.seg button').forEach(b => b.classList.toggle('on', b === s)); li.classList.toggle('kill', s.dataset.v === 'kill'); save(); }
});
// player: Apple clips play directly; Deezer links expire, so fetch a fresh one (JSONP) on tap
const au = document.getElementById('au'); let cur = null;
const reset = () => document.querySelectorAll('.play').forEach(b => { b.textContent = '▶'; b.classList.remove('on'); });
function go(b, url) { au.src = url; au.play().then(() => { b.textContent = '⏸'; b.classList.add('on'); }).catch(() => { b.textContent = '!'; }); }
document.addEventListener('click', e => {
  const b = e.target.closest('.play'); if (!b) return;
  if (b === cur && !au.paused) { au.pause(); reset(); return; }
  reset(); cur = b;
  if (b.dataset.src) return go(b, b.dataset.src);
  b.textContent = '…';
  const cb = 'dz' + Date.now(); const sc = document.createElement('script');
  window[cb] = d => { delete window[cb]; sc.remove(); if (d && d.preview) go(b, d.preview); else b.textContent = '!'; };
  sc.onerror = () => { b.textContent = '!'; }; sc.src = 'https://api.deezer.com/track/' + b.dataset.dz + '?output=jsonp&callback=' + cb;
  document.head.appendChild(sc);
});
au.onended = reset;
function copy(text, btn, label) {
  const done = () => { btn.textContent = 'Copied'; setTimeout(() => btn.textContent = label, 1800); };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback); else fallback();
  function fallback() { const t = document.getElementById('ta'); t.value = text; t.select(); try { document.execCommand('copy'); done(); } catch (e) {} }
}
function picks() {
  const kill = D.deezer.filter(x => st['deezer:' + x.key] === 'kill');
  const ok = D.apple.filter(x => st['apple:' + x.key] === 'ok');
  return [`SLKT review ${D.week}`,
    `Kill (Deezer): ${kill.length ? kill.map(x => `${x.title} — ${x.by} [${x.key}]`).join('; ') : 'none'}`,
    `Approve (Apple): ${ok.length ? ok.map(x => `${x.title} — ${x.by} [${x.key}]`).join('; ') : 'none'}`,
    `Everything else: Deezer stays, Apple skipped.`].join('\n');
}
function sum() {
  const k = D.deezer.filter(x => st['deezer:' + x.key] === 'kill').length, a = D.apple.filter(x => st['apple:' + x.key] === 'ok').length;
  document.getElementById('sum').textContent = `${k} kill · ${a} approve${st.hz ? ' · 19hz ✓' : ''}`;
}
document.getElementById('picks').onclick = e => copy(picks(), e.target, 'Copy my picks');
document.getElementById('copyshop').onclick = e => copy(document.getElementById('shop').textContent, e.target, 'Copy list');
sum();
</script></body></html>
'''

if __name__ == '__main__':
    main()

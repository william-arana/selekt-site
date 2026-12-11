"""Decide which Deezer 30-second previews are good enough to play on the site.

    python3 scripts/preview_check.py TRACK_ID [TRACK_ID ...]   # check tracks and print the verdicts
    python3 scripts/preview_check.py --file clip.mp3            # check a local MP3 (for testing)

Used by fetch_show_data.py. Each Deezer track is checked once; the result is kept in
src/data/preview_checks.json. Tracks Will rejects by ear go in src/data/preview_blocklist.json
and never get a play button, whatever the check says.

A clip passes if EITHER:
  1. groove: bass under 150 Hz for 20+ of its 30 s, a steady kick (109-150 BPM), and no 6 s stretch without bass
  2. drop:   it catches a drop (6 s of thin or no bass, then bass that holds) with 40%+ of the clip after the drop
Tuned on Will's listening of 18 clips (week of Dec 7, 2026), with the same ffmpeg decode GitHub uses:
matches his ear on 15. What it can't hear
(a clip that is all build, vocal-led, or just boring) is what the blocklist is for.
Needs ffmpeg and numpy.
"""
import json, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CHECKS = ROOT / 'src/data/preview_checks.json'
BLOCK = ROOT / 'src/data/preview_blocklist.json'
SR = 44100
BASS_DB = -27      # a half-second window counts as "bass" above this level (low band, dBFS)
VERSION = 1        # bump to re-check every track after changing the rules

def load(p, default):
    return json.loads(p.read_text()) if p.exists() else default

def low_band(path):
    """Mono samples of the clip, low-passed twice at 150 Hz (same as the browser analysis it was tuned on)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-af', 'lowpass=f=150,lowpass=f=150',
                          '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)

def analyze(low):
    win = SR // 2
    n = len(low) // win
    if n < 20:
        return {'v': 'fail', 'why': 'clip too short'}
    w = low[:n * win].reshape(n, win)
    on = (20 * np.log10(np.sqrt((w ** 2).mean(axis=1)) + 1e-9)) > BASS_DB
    gap = longest = 0
    for x in on:
        gap = 0 if x else gap + 1
        longest = max(longest, gap)
    bass, longest_gap = on.sum() * 0.5, longest * 0.5
    # kick: 10 ms low-band envelope, onset strength, autocorrelation at 109-150 BPM
    hop = SR // 100
    m = len(low) // hop
    env = np.abs(low[:m * hop]).reshape(m, hop).mean(axis=1)
    d = np.maximum(0, np.diff(env, prepend=env[0]))
    d = d - d.mean()
    r0 = float((d * d).sum()) or 1.0
    kick = max(float((d[:-lag] * d[lag:]).sum()) / r0 for lag in range(40, 56))
    # drop: 6 s that are mostly bass-less, then bass that holds for the next 4 s (last such point wins)
    drop = None
    for i in range(12, n - 8):
        if not on[i - 1] and on[i] and (~on[i - 12:i]).sum() >= 10 and on[i:i + 8].sum() >= 7:
            drop = i
    after = float(on[drop:].sum()) / n if drop is not None else 0.0
    groove = bass >= 20 and kick >= 0.25 and longest_gap < 6
    dropped = drop is not None and after >= 0.40
    why = []
    if not (groove or dropped):
        if drop is not None: why.append(f'drop at {drop * 0.5:g}s but only {round(after * 100)}% of the clip after it')
        if bass < 20: why.append(f'bass for only {bass:g}s')
        if kick < 0.25: why.append('no steady kick')
        if longest_gap >= 6: why.append(f'{longest_gap:g}s with no bass')
    return {'v': 'pass' if (groove or dropped) else 'fail', 'why': '; '.join(why),
            'bass': float(bass), 'kick': round(kick, 2), 'gap': float(longest_gap),
            'drop': drop * 0.5 if drop is not None else None, 'after': round(after * 100)}

def fresh_track(track_id):
    """Deezer track JSON, never cached: preview links expire after about 15 minutes."""
    for attempt in range(3):
        try:
            req = urllib.request.Request(f'https://api.deezer.com/track/{track_id}', headers={'User-Agent': 'selekt-site'})
            return json.loads(urllib.request.urlopen(req, timeout=20).read())
        except Exception:
            time.sleep(2 + attempt * 2)
    return {}

def check(track_id):
    t = fresh_track(track_id)
    url = t.get('preview')
    if not url:
        return {'v': 'none', 'why': 'no preview on Deezer'}
    with tempfile.NamedTemporaryFile(suffix='.mp3') as f:
        try:
            f.write(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'selekt-site'}), timeout=30).read())
            f.flush()
            return analyze(low_band(f.name))
        except Exception as e:
            return {'v': 'error', 'why': str(e)[:120]}

class Checker:
    """Remembers verdicts between runs and applies the blocklist."""
    def __init__(self):
        self.checks = load(CHECKS, {})
        self.blocked = {str(b['id']): b for b in load(BLOCK, [])}
        self.new = []  # (track_id, title, by, verdict) checked this run, for the pull request

    def playable(self, track_id, title='', by=''):
        k = str(track_id)
        if k in self.blocked:
            return False
        c = self.checks.get(k)
        if not c or c.get('version') != VERSION or c['v'] == 'error':
            c = check(track_id)
            c.update(version=VERSION, title=title, by=by, checked=time.strftime('%Y-%m-%d'))
            self.checks[k] = c
            self.new.append((k, title, by, c))
        return c['v'] == 'pass'

    def save(self):
        CHECKS.write_text(json.dumps(self.checks, ensure_ascii=False, indent=0, sort_keys=True))

    def new_passes(self):
        """This run's newly checked clips that will play (for Will's review sheet)."""
        return [{'key': k, 'title': t, 'by': by} for k, t, by, c in self.new if c['v'] == 'pass' and k not in self.blocked]

    def report(self):
        """Lines for the Monday pull request: what passed (listen and veto) and what didn't."""
        ok = [x for x in self.new if x[3]['v'] == 'pass']
        no = [x for x in self.new if x[3]['v'] != 'pass']
        lines = [f'Previews: {len(ok)} new pass, {len(no)} new fail or none.']
        for k, title, by, c in ok:
            lines.append(f'- [ ] PLAYS: {by} - {title}  https://www.deezer.com/track/{k}')
        for k, title, by, c in no:
            lines.append(f'- link only: {by} - {title} ({c.get("why") or c["v"]})')
        return '\n'.join(lines) + '\n'

if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--file']:
        for p in args[1:]:
            print(p, json.dumps(analyze(low_band(p))))
    elif args[:1] == ['--raw']:  # per-half-second low-band level (dB) and kick, for tuning
        for a in args[1:]:
            t = fresh_track(a)
            with tempfile.NamedTemporaryFile(suffix='.mp3') as f:
                f.write(urllib.request.urlopen(urllib.request.Request(t['preview'], headers={'User-Agent': 'selekt-site'}), timeout=30).read()); f.flush()
                low = low_band(f.name)
            win = SR // 2; n = len(low) // win
            db = (20 * np.log10(np.sqrt((low[:n * win].reshape(n, win) ** 2).mean(axis=1)) + 1e-9)).round(1).tolist()
            print('RAW', a, json.dumps({'db': db, 'k': analyze(low).get('kick')}))
    else:
        for a in args:
            print(a, json.dumps(check(a)))

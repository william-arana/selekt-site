"""Fingerprints for Will's library index (scripts/library.idx). The same code builds the index on his Mac: keep both identical.

scripts/library.idx holds 4-byte SHA-256 fingerprints of "artist|track" for tracks by names on the Selekt list,
mixed with a secret key (GitHub secret LIBRARY_SALT). Without the key nothing can be read from it or tested against it.
Refresh: connect his DJ SANDISK folders to Claude and say "update my library".
"""
import hashlib, re, unicodedata
def n(s): return re.sub(r'[^a-z0-9]+', '', unicodedata.normalize('NFKD', s.lower()))
def who(s): return n(re.sub(r'\(.*?\)', ' ', s))
def tokens(artists):
    return [who(x) for x in re.split(r',|&|\s[xX]\s|\bfeat\.?\s|\bft\.?\s|\bvs\.?\s|\band\s', artists) if who(x)]
FEAT = r'\b(feat|ft)\.?\s+[^()\[\]]*'
PLAIN = r'\((original|extended|original mix|extended mix|extended version|radio edit|radio mix|club mix|main mix)\)'
def base(t):  # the track, any version
    return n(re.sub(FEAT, ' ', re.sub(r'[\(\[].*?[\)\]]', ' ', t.lower())))
def vkey(t):  # this version ("Original/Extended Mix" count as the plain track)
    t = re.sub(r'\[(?![^\]]*\b(mix|remix|edit|version|rework|dub)\b)[^\]]*\]', ' ', t.lower())  # [Label] goes, [X Remix] stays
    t = re.sub(FEAT, ' ', t.replace('[', '(').replace(']', ')')); t = re.sub(PLAIN, ' ', t)
    return n(t)
def remixers(t):  # "Mila (Bedouin Remix)" -> ['bedouin']: a remix counts under its remixer too
    return [who(x) for m in re.findall(r'[\(\[]([^\)\]]+?)\s+(?:remix|edit|rework|re-edit|mix)[\)\]]', t, re.I)
            for x in re.split(r',|&|\s[xX]\s|\band\s', m) if who(x)]
def h(salt, key): return hashlib.sha256((salt + key).encode()).digest()[:4]

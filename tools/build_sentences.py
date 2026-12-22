"""Sentence bank for the "Complete the sentence" game.

Run (in an environment with slovnet, navec and razdel):
  python -I tools/build_sentences.py data.js raw/lit sents.js NAVEC.tar SLOVNET_MORPH.tar [K] [M]

Reads the public-domain works raw/lit/<id>.txt (never raw/lit/custom/), splits them into
sentences, finds every token that is an inflected form of a noun, verb or adjective of
data.js, and tags each candidate sentence with slovnet's contextual morphology tagger.
The tagger decides which word a written form belongs to (стали: стать or сталь) and which
form it is there (книги: gen. sg. or nom./acc. pl.); occurrences it cannot place are dropped.
Keeps up to K sentences per word form and M per word, short ones and different books first.

Output sents.js:  SENTS={works:[id..], ch:[[chapter label..] per work], s:["sentence"..], sw:"<work.chapter per sentence, base36, comma>",
  w:{"<pos>|<lemma>":"<sid>.<start>.<cell mask>,..."}}   (all numbers base 36)
"""
import json, re, sys, time, collections, random
sys.stdout.reconfigure(encoding="utf-8")
from razdel import sentenize, tokenize

DATA, LIT, OUT, NAVEC, MORPH = sys.argv[1:6]
K = int(sys.argv[6]) if len(sys.argv) > 6 else 8
M = int(sys.argv[7]) if len(sys.argv) > 7 else 60

s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
norm = lambda x: x.replace("'", '').replace('\u0301', '').replace('ё', 'е').lower()


def unpack(lemma, c):
    out = []
    for v in c.split('|'):
        m = re.match(r'(\d+)(.*)', v)
        out.append(lemma[:int(m.group(1))] + m.group(2) if m else v)
    return [x for x in out if x]


# the app's word list, in the app's order: nouns, verbs, adjectives, other
W = []
for r in D['n']: W.append(('n', r[0], [unpack(r[0], c) for c in r[4]]))
for r in D['v']: W.append(('v', r[0], [unpack(r[0], c) for c in r[4]]))
for r in D['a']: W.append(('a', r[0], [unpack(r[0], c) for c in r[2]]))
for r in D['o']: W.append(('o', r[0], []))
forms = collections.defaultdict(lambda: collections.defaultdict(int))  # form -> {word: cell mask}
for wi, (pos, lemma, cells) in enumerate(W):
    forms[norm(lemma)][wi] |= 0
    for ci, c in enumerate(cells):
        for f in c:
            forms[norm(f)][wi] |= 1 << ci
print(len(W), 'words,', len(forms), 'written forms')

# ---- sentences
OLD = re.compile(r'[ѣіѳѵ]|[бвгджзклмнпрстфхцчшщ]ъ\b', re.I)
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lit_chapters import chapters as lit_chapters
works = [x[0] for x in D['lit']]
sents, swork, schap, chap_labels = [], [], [], []
for wk, wid in enumerate(works):
    # the chapter split chapter review uses (raw/lit/pages/<id>.json), so every sentence knows its chapter
    pp = f'{LIT}/pages/{wid}.json'
    units = lit_chapters(json.load(open(pp, encoding='utf-8'))) if os.path.exists(pp) else []
    if not units and os.path.exists(f'{LIT}/{wid}.txt'):   # one-piece works (Шинель, Муму): no chapter
        units = [('', open(f'{LIT}/{wid}.txt', encoding='utf-8').read())]
    chap_labels.append([lab for lab, _ in units])
    for ci, (lab, txt) in enumerate(units):
      for para in re.split(r'\n\s*\n', txt):
        para = re.sub(r'\s+', ' ', para).strip()
        for sn in sentenize(para):
            t = sn.text.strip().lstrip('—–- ').strip()
            n = len(t.split())
            if 5 <= n <= 30 and len(t) <= 220 and not OLD.search(t) and not re.search(r'[A-Za-z]{3}|\d{3}|\[|\]|\*', t) and re.match(r'[«"(]?[А-ЯЁ]', t):
                sents.append(t); swork.append(wk); schap.append(ci)
print(len(sents), 'sentences')

# ---- candidate occurrences: an inflected form of some noun / verb / adjective
occ = collections.defaultdict(list)   # (word set, form) -> [(sid, start, token index)]
toks = []
for sid, t in enumerate(sents):
    tk = list(tokenize(t)); toks.append(tk)
    for ti, x in enumerate(tk):
        w = x.text
        if not re.fullmatch(r'[А-Яа-яЁё]+(-[а-яё]+)?', w) or len(w) < 2:
            continue
        if ti > 0 and w[0].isupper():   # capitalised inside a sentence: a name
            continue
        c = forms.get(norm(w))
        if not c:
            continue
        nva = [wi for wi in c if W[wi][0] in 'nva' and norm(W[wi][1]) != norm(w)]
        if nva:
            occ[(tuple(sorted(c)), norm(w))].append((sid, x.start, ti))
print(len(occ), 'word forms found;', sum(len(v) for v in occ.values()), 'occurrences')

# cap before tagging: per form keep a spread of up to 4*K, shortest first among a random sample
random.seed(1)
need = set()
for k, v in occ.items():
    if len(v) > 4 * K:
        v = sorted(random.sample(v, min(len(v), 12 * K)), key=lambda o: len(sents[o[0]]))[:4 * K]
        occ[k] = v
    for o in v:
        need.add(o[0])
need = sorted(need)
print(len(need), 'sentences to tag')

from navec import Navec
from slovnet import Morph
morph = Morph.load(MORPH, batch_size=64); morph.navec(Navec.load(NAVEC))
tags = {}
t0 = time.time()
for i, doc in enumerate(morph.map([[x.text for x in toks[sid]] for sid in need])):
    tags[need[i]] = [(t.pos, t.feats) for t in doc.tokens]
    if i % 20000 == 0:
        print(' ', i, f'{time.time() - t0:.0f}s')

CASE = {'Nom': 0, 'Gen': 1, 'Par': 1, 'Dat': 2, 'Acc': 3, 'Ins': 4, 'Loc': 5}
GEN = {'Masc': 0, 'Fem': 1, 'Neut': 2}


def cells_for(pos, p, f):
    """The trainer cells compatible with the tag; None when the tag is not this part of speech."""
    if pos == 'n':
        if p not in ('NOUN', 'PROPN'): return None
        c, n = CASE.get(f.get('Case')), f.get('Number')
        out = set(range(12))
        if c is not None: out &= {c, c + 6}
        if n == 'Sing': out &= set(range(6))
        if n == 'Plur': out &= set(range(6, 12))
        return out
    if pos == 'v':
        if p not in ('VERB', 'AUX'): return None
        if f.get('VerbForm') in ('Inf', 'Part', 'Conv'): return set()
        if f.get('Mood') == 'Imp': return {10, 11} if 'Number' not in f else {10 if f['Number'] == 'Sing' else 11}
        if f.get('Tense') == 'Past':
            if f.get('Number') == 'Plur': return {9}
            return {6 + GEN[f['Gender']]} if f.get('Gender') in GEN else {6, 7, 8}
        pr, n = f.get('Person'), f.get('Number')
        out = set(range(6))
        if pr: out &= {int(pr) - 1, int(pr) + 2}
        if n == 'Sing': out &= {0, 1, 2}
        if n == 'Plur': out &= {3, 4, 5}
        return out
    if pos == 'a':
        if f.get('Degree') == 'Cmp' and p in ('ADJ', 'ADV'): return {28}
        if p != 'ADJ': return None
        if f.get('Variant') == 'Short':
            return {27} if f.get('Number') == 'Plur' else {24 + GEN[f['Gender']]} if f.get('Gender') in GEN else {24, 25, 26}
        c = CASE.get(f.get('Case'))
        g = 3 if f.get('Number') == 'Plur' else GEN.get(f.get('Gender'))
        return {i for i in range(24) if (c is None or i // 4 == c) and (g is None or i % 4 == g)}
    return None


# ---- resolve each occurrence to one word and its cells
bank = collections.defaultdict(lambda: collections.defaultdict(list))  # word -> form -> [(sid, start, mask)]
amb = drop = 0
for (cands, fm), v in occ.items():
    for sid, start, ti in v:
        p, f = tags[sid][ti]
        hit = []
        for wi in cands:
            pos = W[wi][0]
            if pos == 'o':
                if p in ('PRON', 'DET', 'ADP', 'CCONJ', 'SCONJ', 'PART', 'ADV', 'NUM', 'INTJ'): hit.append((wi, 0))
                continue
            mask = forms[fm][wi]
            cs = cells_for(pos, p, f)
            if cs is None or not mask:
                continue
            m2 = sum(1 << c for c in cs if mask >> c & 1)
            hit.append((wi, m2 or mask))
        real = [h for h in hit if W[h[0]][0] != 'o']
        if len(real) != 1 or len(hit) != 1:
            drop += 1; continue
        wi, mask = real[0]
        if norm(W[wi][1]) == fm and W[wi][0] != 'v':
            continue    # the dictionary form itself
        amb += len(cands) > 1
        bank[wi][fm].append((sid, start, mask))
print('kept for', len(bank), 'words;', amb, 'from forms of several words;', drop, 'dropped as unplaceable')

# ---- choose: per form up to K, per word up to M; single-cell, mid-length, different books first
def score(o):
    sid, _, mask = o
    n = len(sents[sid].split())
    return (bin(mask).count('1') > 1, abs(n - 12) // 4, random.random())

chosen = {}
for wi, fs in bank.items():
    per = {fm: sorted(v, key=score) for fm, v in fs.items()}
    picked = {fm: [] for fm in per}
    for fm, v in per.items():   # round-robin over books inside a form
        seen = set()
        for o in v:
            if len(picked[fm]) >= K: break
            if swork[o[0]] in seen and len(set(swork[x[0]] for x in v)) > len(seen): continue
            seen.add(swork[o[0]]); picked[fm].append(o)
        for o in v:
            if len(picked[fm]) >= K: break
            if o not in picked[fm]: picked[fm].append(o)
    out, r = [], 0
    while len(out) < M and any(len(x) > r for x in picked.values()):   # round-robin over forms
        for fm in picked:
            if r < len(picked[fm]) and len(out) < M: out.append(picked[fm][r])
        r += 1
    chosen[wi] = out

used = sorted({o[0] for v in chosen.values() for o in v})
newid = {sid: i for i, sid in enumerate(used)}
def b36(n):
    d = '0123456789abcdefghijklmnopqrstuvwxyz'; o = ''
    while True:
        o = d[n % 36] + o; n //= 36
        if not n: return o
res = {'works': works, 'ch': chap_labels, 's': [sents[i] for i in used], 'sw': ','.join(f'{b36(swork[i])}.{b36(schap[i])}' for i in used),
       'w': {f'{W[wi][0]}|{W[wi][1]}': ','.join(f'{b36(newid[s])}.{b36(st)}.{b36(m)}' for s, st, m in v) for wi, v in chosen.items()}}
js = 'window.SENTS=' + json.dumps(res, ensure_ascii=False, separators=(',', ':')) + ';'
open(OUT, 'w', encoding='utf-8').write(js)
tot = sum(len(v) for v in chosen.values())
print(f'{len(used)} sentences, {tot} examples for {len(chosen)} words; {len(js.encode()) / 1e6:.1f} MB')
rk = {}
for r in D['n'] + D['v']: rk[r[0]] = r[5]
for r in D['a']: rk.setdefault(r[0], r[3])
for lim in (1000, 2000, 5000, 20000):
    ws = [wi for wi, (p, l, _) in enumerate(W) if p in 'nva' and rk.get(l, 1e9) <= lim]
    hv = [len(chosen.get(wi, [])) for wi in ws]
    print(f'top {lim}: {sum(1 for h in hv if h)} of {len(ws)} have sentences; median examples {sorted(hv)[len(hv) // 2]}')

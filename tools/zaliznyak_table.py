"""Sort the most frequent nouns into Zaliznyak's declension table and find variation in each slot.

Run with:  python -I tools/zaliznyak_table.py data.js raw/wikt/zaliznyak.json 1000 out.json
Wiktionary gives each noun's index (tools/fetch_zaliznyak.py). Where a page lists several (homonyms),
the one whose stress scheme fits the trainer's forms is used. Inside each slot, the nouns are grouped
again by their actual endings and stress (declpat.signature), which shows variation within a slot.
"""
import collections, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from declpat import signature, scheme, parse_index, short, plain, special, fits
sys.stdout.reconfigure(encoding="utf-8")

DATA, ZAL, N, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('{'):s.rindex('}') + 1])
Z = json.load(open(ZAL, encoding='utf-8'))


def unpack(lem, x):
    m = re.match(r'^(\d+)', x)
    return lem[:int(m.group(1))] + x[len(m.group(1)):] if m else x


nouns = sorted(D['n'], key=lambda r: r[5])
for r in nouns:
    r.append([[unpack(r[0], v) for v in c.split('|')] if c else [] for c in r[4]])   # r[7] = cells

CASE = ['им.', 'род.', 'дат.', 'вин.', 'тв.', 'пр.']
CELL = [f'{c} ед.' for c in CASE] + [f'{c} мн.' for c in CASE]
rows, stats = [], collections.Counter()
for rank, r in enumerate(nouns[:N], 1):
    lem, en, g, anim, cells = r[0], r[1], r[2], r[3], r[-1]
    ours = scheme(cells, g, anim) if cells and any(cells) else None
    if cells and len({tuple(c) for c in cells}) == 1:
        ours = ''  # indeclinable: Zaliznyak's type 0 has no stress scheme
    cands = [z for z in (parse_index(ix) for ix, kv in Z.get(plain(lem), [])) if z]
    kv_all = [kv for ix, kv in Z.get(plain(lem), [])]
    pick = None
    for z in cands:  # same gender and the stress scheme the forms show
        if z['stress'] == ours and (z['gender'] == g or z['gender'] == 'mf'):
            pick = z; break
    if not pick:
        pick = next((z for z in cands if z['stress'] == ours), None)
    if not pick:
        pick = next((z for z in cands if z['gender'] == g), cands[0] if cands else None)
        stats['mismatch' if pick and ours else 'no index' if not pick else 'no forms'] += 1
    else:
        stats['agree'] += 1
    rows.append(dict(rank=rank, wrank=r[5], lemma=lem, en=en.split(';')[0][:40], g=g, anim=anim, ours=ours,
                     z=pick, idx=short(pick) if pick else None, sig=signature(cells) if cells else None,
                     forms=[c[0] if c else '' for c in cells], ncand=len(cands)))
print(stats)
for x in rows:
    x['spec'] = special(nouns[x["rank"] - 1][-1])
# singular- or plural-only nouns join the commonest full pattern they fit, in their own slot if possible
full = collections.Counter(x['sig'] for x in rows if x['sig'] and '-' not in x['sig'])
for x in rows:
    x['psig'] = x['sig']
    if x['sig'] and '-' in x['sig']:
        same = collections.Counter(y['sig'] for y in rows if y['idx'] == x['idx'] and y['sig'] in full)
        for cand in [k for k, _ in same.most_common()] + [k for k, _ in full.most_common()]:
            if fits(x['sig'], cand):
                x['psig'] = cand
                break

# variation inside each slot: the same index (gender, type, *, °, stress, circles, ё) but different forms
slots = collections.defaultdict(list)
for x in rows:
    if x['z']:
        slots[x['idx']].append(x)
variation = {}
for k, xs in slots.items():
    by = collections.defaultdict(list)
    for x in xs:
        if x['psig']:
            by[x['psig']].append(x)
    if len(by) > 1:
        groups = sorted(by.values(), key=len, reverse=True)
        base = groups[0][0]
        out = []
        for gr in groups:
            a = gr[0]
            diff = [CELL[i] for i in range(12) if a['forms'][i] and base['forms'][i]
                    and (a['psig'] or '').split('.')[i] != (base['psig'] or '').split('.')[i]]
            out.append(dict(n=len(gr), words=[w['lemma'] for w in gr], diff=diff,
                            extra=sorted({e for w in gr for e in w['z']['extra'] + w['spec']})))
        variation[k] = out
# our own patterns: endings + stress, most frequent first
pat = collections.defaultdict(list)
for x in rows:
    if x['psig']:
        pat[x['psig']].append(x)
patterns = sorted(pat.values(), key=len, reverse=True)
json.dump(dict(rows=rows, variation=variation, stats=stats,
               patterns=[dict(n=len(p), idx=collections.Counter(w['idx'] for w in p).most_common(3),
                              words=[w['lemma'] for w in p], sig=p[0]['sig']) for p in patterns]),
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print('slots used:', len(slots), '| slots with variation:', len(variation), '| our patterns:', len(patterns))
for k, v in sorted(variation.items(), key=lambda kv: -sum(g['n'] for g in kv[1]))[:12]:
    print(k, [(g['n'], g['words'][:4], g['diff'], g['extra']) for g in v[:4]])
mm = [x for x in rows if x['z'] and x['ours'] and x['z']['stress'] != x['ours']]
print('mismatches:', [(x['lemma'], x['idx'], x['ours']) for x in mm][:40])

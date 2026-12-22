"""Build compact game data (data.js).

Run with:  python -I build_data.py raw .

Sources (all in raw/):
  nouns.csv, verbs.csv, adjectives.csv, others.csv  OpenRussian dictionary (forms, stress, English)
  freq/freqrnc2011.csv   Russian National Corpus frequency dictionary (Lyashevskaya & Sharoff 2011):
                         gives every word one overall rank and checks its part of speech
  lit/*.txt              texts from fetch_lit.py; lit/custom/<Author> - <Title>.txt for your own

A dictionary word is used only if the frequency dictionary has the same lemma with the same
part of speech; that filters out many odd OpenRussian entries.
Forms keep OpenRussian's stress notation: an apostrophe after the stressed vowel.
"""
import csv, glob, json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools"))
from lit_chapters import chapters as lit_chapters
import declpat
import conjpat
ASPX_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'raw', 'wikt', 'aspect.json')
ASPX = json.load(open(ASPX_F, encoding='utf-8')) if os.path.exists(ASPX_F) else {}  # tools/fetch_aspect.py
sys.stdout.reconfigure(encoding="utf-8")

RAW, OUT = sys.argv[1], sys.argv[2]
FULL_MAX = 20000      # words up to this overall rank carry all their forms
MIN_LIT_CHARS = 5000  # skip "works" whose download is only an index page

CYR = re.compile(r"^[а-яё']+$")
loose = lambda s: s.replace("'", '').replace('ё', 'е').lower()


def clean_cell(v):
    """Return the clean variants of one messy cell."""
    if not v:
        return []
    v = v.replace('`', '')
    out = []
    for part in re.split(r"[,;/]+", v):
        part = part.strip().replace('(', '').replace(')', '').strip()
        if not part or part.startswith('*'):
            continue
        part = part.lower()
        if not CYR.match(part):
            continue
        part = re.sub(r"(?<![аеёиоуыэюя])'", '', part)
        if part not in out:
            out.append(part)
    return out


def split_top(s, sep):
    """Split on sep, but not inside parentheses."""
    out, depth, cur = [], 0, ''
    for ch in s:
        depth += (ch == '(') - (ch == ')')
        if ch == sep and depth <= 0:
            out.append(cur); cur = ''
        else:
            cur += ch
    return [x.strip() for x in out + [cur] if x.strip()]


def first_en(s, n=12):
    """Keep up to n meanings, grouped by sense: 'a, b; c' (senses separated by ';')."""
    senses, left = [], n
    for sense in split_top(s or '', ';'):
        items = split_top(sense, ',')[:left]
        if items:
            senses.append(', '.join(items)); left -= len(items)
        if left <= 0:
            break
    return '; '.join(senses)


def rows(name):
    with open(f"{RAW}/{name}.csv", encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='\t'))


# ---------------- frequency ranks ----------------
POSMAP = {'s': 'n', 'v': 'v', 'a': 'a', 'apro': 'a', 'anum': 'a', 'adv': 'o', 'advpro': 'o', 'pr': 'o',
          'conj': 'o', 'part': 'o', 'spro': 'o', 'intj': 'o', 'num': 'o'}
freq = []
with open(f"{RAW}/freq/freqrnc2011.csv", encoding='utf-8') as f:
    next(f)
    for line in f:
        lem, fpos, ipm = line.rstrip('\n').split('\t')[:3]
        if fpos in POSMAP:
            freq.append((float(ipm), loose(lem), POSMAP[fpos]))
freq.sort(key=lambda x: -x[0])
RANK = {}
for i, (_, lem, pos) in enumerate(freq):
    RANK.setdefault((lem, pos), i + 1)

# ---------------- dictionary words ----------------
NCOLS = ['sg_nom', 'sg_gen', 'sg_dat', 'sg_acc', 'sg_inst', 'sg_prep',
         'pl_nom', 'pl_gen', 'pl_dat', 'pl_acc', 'pl_inst', 'pl_prep']
VCOLS = ['presfut_sg1', 'presfut_sg2', 'presfut_sg3', 'presfut_pl1', 'presfut_pl2', 'presfut_pl3',
         'past_m', 'past_f', 'past_n', 'past_pl', 'imperative_sg', 'imperative_pl']
ACOLS = [f'decl_{g}_{c}' for c in ['nom', 'gen', 'dat', 'acc', 'inst', 'prep'] for g in ['m', 'f', 'n', 'pl']]
ACOLS += ['short_m', 'short_f', 'short_n', 'short_pl', 'comparative']
FIX = {
    ('год', 'n'): {'pl_nom': "го'ды, года'", 'pl_gen': "ле'т, годо'в", 'pl_dat': "года'м",
                   'pl_acc': "го'ды, года'", 'pl_inst': "года'ми", 'pl_prep': "года'х"},
    ('быть', 'v'): {'presfut_sg1': "бу'ду", 'presfut_sg2': "бу'дешь", 'presfut_sg3': "бу'дет",
                    'presfut_pl1': "бу'дем", 'presfut_pl2': "бу'дете", 'presfut_pl3': "бу'дут"},
}
SPEC = {'n': ('nouns', NCOLS, 6), 'v': ('verbs', VCOLS, 8), 'a': ('adjectives', ACOLS, 20), 'o': ('others', [], 0)}

words = {}  # (loose lemma, pos) -> record
all_forms = []  # (loose form, key) for the literature lemmatizer
stressed_verb = {}
for pos, (fname, cols, need) in SPEC.items():
    for r in rows(fname):
        b = r['bare']
        if pos == 'v' and b and b not in stressed_verb:
            acc = clean_cell(r['accented'])
            stressed_verb[b] = acc[0] if acc else b
        if not b or not b[0].islower() or not CYR.match(b) or not r['translations_en']:
            continue
        key = (loose(b), pos)
        if key in words or key not in RANK:
            continue
        r.update(FIX.get((b, pos), {}))
        forms = [clean_cell(r[c]) for c in cols]
        full = bool(cols) and sum(1 for f in forms if f) >= need \
            and not (pos == 'n' and r['indeclinable'] == '1')  # rank limit applied after re-ranking
        lemma = (clean_cell(r['accented']) or [b])[0]
        rec = {'pos': pos, 'rank': RANK[key], 'lemma': lemma, 'en': first_en(r['translations_en']),
               'forms': ['|'.join(f) for f in forms] if full else [], 'rnc': RANK[key]}
        if pos == 'n':
            rec['g'] = r['gender'] or ''
            rec['anim'] = int(r['animate'] == '1')
        if pos == 'v':
            rec['asp'] = 'i*' if b == 'быть' else {'imperfective': 'i', 'perfective': 'p'}.get(r['aspect'], '')
            if not rec['asp']:  # blank in the source: ru.wiktionary's reading (b biaspectual, h aspect differs by meaning)
                rec['asp'] = ASPX.get(b.replace("'", ''), '')
            rec['partner'] = [p.strip() for p in re.split(r'[;,]', r['partner'] or '') if p.strip() not in ('', '-')]
        words[key] = rec
        all_forms.append((loose(b), key))
        for f in forms:
            for v in f:
                all_forms.append((loose(v), key))
for rec in words.values():
    if rec['pos'] == 'v':
        rec['partner'] = [stressed_verb[p] for p in rec['partner'] if p in stressed_verb]

# ---------------- literature ----------------
works = []
conf = json.load(open('lit_works.json', encoding='utf-8')) if os.path.exists('lit_works.json') else []
for wid, author, title, _ in conf:
    p = f"{RAW}/lit/{wid}.txt"
    if os.path.exists(p):
        works.append((wid, author, title, p))
CUSTOM = sys.argv[3] if len(sys.argv) > 3 else f"{RAW}/lit/custom"
for p in sorted(glob.glob(f"{CUSTOM}/*.txt")):
    name = os.path.splitext(os.path.basename(p))[0]
    author, _, title = name.partition(' - ')
    works.append(('custom-' + re.sub(r'\W+', '-', name.lower()), author.strip(), (title or name).strip(), p))

# ---------------- Wiktionary: meanings by homonym, and missing form tables ----------------
# raw/wikt/ru_compact.json from tools/wikt_extract.py (English Wiktionary via kaikki.org, CC BY-SA 4.0).
# English: one block per same-sounding word, joined by ' ‖ '; senses by '; ', alternatives by ', '.
# Forms: only fill tables OpenRussian leaves empty, so OpenRussian stays the main source of forms.
WIKT = f"{RAW}/wikt/ru_compact.json"
CASE = ['nominative', 'genitive', 'dative', 'accusative', 'instrumental', 'prepositional']
PERS = [('first-person', 'singular'), ('second-person', 'singular'), ('third-person', 'singular'),
        ('first-person', 'plural'), ('second-person', 'plural'), ('third-person', 'plural')]


def wform(f):
    """Wiktionary form -> OpenRussian notation (apostrophe after the stressed vowel); None if unusable."""
    f = re.sub(r'\([^)]*\)', '', f).replace('\u0300', '').replace('\u0301', "'").lower().strip()
    f = re.sub(r"(?<![аеёиоуыэюя])'", '', f)
    ok = f and re.fullmatch(r"[а-яё'\-]+", f) and not f.endswith('ъ')  # -ъ: pre-1918 spelling
    return f if ok else None


def wcells(pos, forms):
    def pick(*need, no=()):
        out = []
        for f, tags in forms:
            t = set(tags)
            if all(n in t for n in need) and not t & set(no):
                v = wform(f)
                if v and v not in out:
                    out.append(v)
        return out
    if pos == 'n':
        return [pick(c, num, no=('participle',)) for num in ('singular', 'plural') for c in CASE]
    if pos == 'v':
        cells = []
        for p_, n_ in PERS:
            cells.append(pick(p_, n_, 'present', no=('participle', 'imperative')) or
                         pick(p_, n_, 'future', no=('participle', 'imperative')))
        cells += [pick('past', 'masculine', 'singular'), pick('past', 'feminine', 'singular'),
                  pick('past', 'neuter', 'singular'), pick('past', 'plural', no=('participle',))]
        cells += [pick('imperative', 'singular'), pick('imperative', 'plural')]
        return cells
    cells = []
    for c in CASE:
        for g in ('masculine', 'feminine', 'neuter', 'plural'):
            if c == 'accusative' and g in ('masculine', 'plural'):
                cells.append(pick(c, g, 'inanimate', no=('short-form',)) + pick(c, g, 'animate', no=('short-form',)))
            else:
                cells.append(pick(c, g, no=('short-form', 'animate', 'inanimate') if g != 'feminine' else ('short-form',)))
    cells += [pick('short-form', g) for g in ('masculine', 'feminine', 'neuter', 'plural')]
    cells.append(pick('comparative'))
    return cells


def tidy(en):
    """Drop Wiktionary's etymology notes in brackets: (verbal noun of холоди́ть (xolodítʹ) ...)."""
    for _ in range(3):
        en = re.sub(r'\s*\((?:[^()]*[а-яёʹ\u0301\u00c0-\u024f][^()]*|[^()]*\b(?:of|from|nomen[^()]*)\s*)\)', '', en)
    return re.sub(r'\s+([,;])', r'\1', en).strip()


normw = lambda s: [w for w in re.sub(r'[^a-z ]', ' ', re.sub(r'\(.*?\)', ' ', s.lower())).split() if w not in ('to', 'a', 'an', 'the', 'be')]
if os.path.exists(WIKT):
    wk = json.load(open(WIKT, encoding='utf-8'))
    n_en = n_forms = 0
    for key, rec in words.items():
        ents = wk.get(f"{key[0]}|{key[1]}")
        if not ents:
            continue
        groups = [e['en'][:6] for e in ents if e['en']][:4]
        if groups:
            if len(groups) == 1 and sum(len(split_top(g, ',')) for g in groups[0]) < 3:
                have = {' '.join(normw(x)) for g in groups[0] for x in split_top(g, ',')}
                extra = [x for x in split_top(rec['en'].replace(';', ','), ',') if ' '.join(normw(x)) not in have]
                if extra:
                    groups[0] = groups[0] + [', '.join(extra[:6])]
            rec['en'] = tidy(' ‖ '.join('; '.join(g) for g in groups))
            n_en += 1
        if not rec['forms'] and key[1] in ('n', 'v', 'a'):
            need = SPEC[key[1]][2]
            ent = max(ents, key=lambda e: len(e['forms']))
            cells = wcells(key[1], ent['forms'])
            if sum(1 for c in cells if c) >= need:
                rec['forms'] = ['|'.join(c) for c in cells]
                n_forms += 1
                for c in cells:
                    for v in c:
                        all_forms.append((loose(v), key))
    print(f'wiktionary: meanings for {n_en} words, form tables added for {n_forms}')

    # Noun tables: where English Wiktionary (generated from Zaliznyak's indices) disagrees with
    # OpenRussian on a form's stress or ending, take Wiktionary's (контро́ля, not контроля́).
    # The Wiktionary entry used is the one whose letters match OpenRussian's table (homonyms).
    # A second locative in OpenRussian's prepositional (в лесу́) stays, after the ordinary form.
    def same(a, b):
        return a == b or (a.replace("'", '') == b.replace("'", '') and ("'" not in a or "'" not in b))
    fixed_cells = fixed_words = 0
    for key, rec in words.items():
        if key[1] != 'n' or not rec['forms']:
            continue
        ents = wk.get(f"{key[0]}|n") or []
        orc = [c.split('|') if c else [] for c in rec['forms']]
        fitting = []
        for e in ents:
            wc = wcells('n', e['forms'])
            if wc[0] and not any(same(rec['lemma'], x) for x in wc[0]):
                continue  # another word spelled the same (сведе́ние / све́дение)
            sc = sum(1 for a, b in zip(orc, wc) if a and b and
                     {x.replace("'", '') for x in a} & {x.replace("'", '') for x in b})
            if sc >= 8:
                fitting.append((sc, wc))
        if not fitting:
            continue
        best = max(fitting, key=lambda t: t[0])[1]
        anyw = [sum((wc[i] for sc, wc in fitting), []) for i in range(12)]  # all homonyms' variants
        changed = False
        for i, (a, b) in enumerate(zip(orc, best)):
            if not a or not b or any(same(x, y) for x in a for y in anyw[i]):
                continue
            loc = [x for x in a if i == 5 and re.search(r"[уює]'$", x)]
            orc[i] = b + [x for x in loc if x not in b]
            fixed_cells += 1
            changed = True
            for v in b:
                all_forms.append((loose(v), key))
        # ordinary prepositional first: о го́де, then в году́
        p5 = sorted(orc[5], key=lambda x: bool(re.search(r"[ую]'$", x))) if orc[5] else orc[5]
        if p5 != orc[5]:
            orc[5] = p5
            changed = True
        if changed:
            fixed_words += 1
            rec['forms'] = ['|'.join(c) for c in orc]
    print(f'wiktionary: noun forms corrected in {fixed_cells} cells of {fixed_words} words')

best = {}  # loose form -> most frequent word that has this form
for form, key in all_forms:
    if form not in best or words[key]['rank'] < words[best[form]]['rank']:
        best[form] = key

# ---------------- spoken frequency: film and TV subtitles ----------------
# OpenSubtitles 2018 word-form counts (hermitdave/FrequencyWords, CC BY-SA 4.0), raw/freq/subs/ru_full.txt.
# Forms are lemmatized with pymorphy3 (cached in lemmas.tsv); each word then keeps the better
# of its two ranks (written RNC, spoken subtitles), so everyday speech words are not ranked too rare.
SUBS = f"{RAW}/freq/subs/ru_full.txt"
SUBS_CACHE = f"{RAW}/freq/subs/lemmas.tsv"
PM_POS = {'NOUN': 'n', 'VERB': 'v', 'INFN': 'v', 'PRTF': 'v', 'PRTS': 'v', 'GRND': 'v',
          'ADJF': 'a', 'ADJS': 'a', 'COMP': 'a'}


SUBS_SKIP = {'мен'}  # English 'man' in names (Человек-паук... Айрон мен), not gen. pl. of мена


def subtitle_lemmas():
    """(loose lemma, pos) -> count, each form counted for its most likely pymorphy3 reading."""
    if os.path.exists(SUBS_CACHE) and os.path.getmtime(SUBS_CACHE) > os.path.getmtime(SUBS):
        out = {}
        for line in open(SUBS_CACHE, encoding='utf-8'):
            l, pos, c = line.rstrip('\n').split('\t')
            out[(l, pos)] = float(c)
        return out
    import pymorphy3
    morph = pymorphy3.MorphAnalyzer()
    out = {}
    with open(SUBS, encoding='utf-8') as f:
        for line in f:
            w, _, c = line.rstrip('\n').rpartition(' ')
            if not c.isdigit() or int(c) < 3 or not CYR.match(w) or w in SUBS_SKIP:
                continue
            # one reading per form (splitting leaks counts: почти -> почтить). Among readings about as
            # likely as the best one (ладно: ладный / ладно), take the one more frequent in the RNC.
            ps = morph.parse(w)
            top = ps[0].score
            keys = [(loose(p.normal_form), PM_POS.get(p.tag.POS, 'o')) for p in ps if p.score >= top * 0.4]
            k = min(keys, key=lambda k: RANK.get(k, 10**9))
            out[k] = out.get(k, 0) + int(c)
    with open(SUBS_CACHE, 'w', encoding='utf-8') as f:
        for (l, pos), c in out.items():
            f.write(f"{l}\t{pos}\t{c:.1f}\n")
    return out


if os.path.exists(SUBS):
    sub = {k: c for k, c in subtitle_lemmas().items() if k in words}
    SUBRANK = {k: i + 1 for i, k in enumerate(sorted(sub, key=lambda k: -sub[k]))}
    order_all = sorted(words, key=lambda k: (min(words[k]['rnc'], SUBRANK.get(k, 10**9)), words[k]['rnc']))
    for i, k in enumerate(order_all):
        words[k]['rank'] = i + 1
        words[k]['sub'] = SUBRANK.get(k)
    print(f'subtitles: {len(sub)} words counted')
for rec in words.values():
    if rec['rank'] > FULL_MAX:
        rec['forms'] = []

HEAD = re.compile(r"^(?:глава\s+)?(?:[ivxlc]+|\d{1,3})\.?$|^глава\s+\S.{0,40}$", re.I)


def split_chapters(text):
    """Split a clean text at heading lines (I, II, 12., Глава 3, == X ==). [] if fewer than 2."""
    chapters, label, buf = [], None, []
    for line in text.splitlines():
        h = line.strip().strip('=').strip()
        if h and HEAD.match(h):
            if label is not None or len(''.join(buf)) > 500:
                chapters.append([label or 'Начало', '\n'.join(buf)])
            label, buf = h, []
        else:
            buf.append(line)
    chapters.append([label or 'Начало', '\n'.join(buf)])
    return chapters if len(chapters) >= 2 else []


def lemmas(text):
    found = set()
    for tok in re.findall(r"[а-яё]+(?:-[а-яё]+)*", text.lower()):
        k = best.get(loose(tok))
        if k:
            found.add(k)
    return found


lit_sets = []
for wid, author, title, p in works:
    text = open(p, encoding='utf-8', errors='replace').read()
    if len(text) < MIN_LIT_CHARS:
        print('skip (too short)', wid)
        continue
    if wid.startswith('custom-'):
        chapters = [(lab, lemmas(t)) for lab, t in split_chapters(text)]
    else:  # Wikisource works: chapters from the page-by-page download (tools/fetch_lit_pages.py)
        pp = os.path.join(os.path.dirname(p), 'pages', wid + '.json')
        chapters = [(lab, lemmas(t)) for lab, t in lit_chapters(json.load(open(pp, encoding='utf-8')))] if os.path.exists(pp) else []
    found = lemmas(text)
    lit_sets.append((wid, author, title, found, chapters))
    print(f'{wid}: {len(found)} words, {len(chapters)} chapters')

# ---------------- choose and order words ----------------
in_lit = set().union(*[x[3] for x in lit_sets]) if lit_sets else set()
keep = [k for k, r in words.items() if r['rank'] <= FULL_MAX or k in in_lit]
order = {'n': 0, 'v': 1, 'a': 2, 'o': 3}
keep.sort(key=lambda k: (order[k[1]], words[k]['rank']))
index = {k: i for i, k in enumerate(keep)}


def pack(lemma, forms):
    """Encode each variant as <shared-prefix-length-with-lemma><rest> to shrink the file."""
    out = []
    for f in forms:
        vs = []
        for v in f.split('|') if f else []:
            k = 0
            while k < len(v) and k < len(lemma) and v[k] == lemma[k]:
                k += 1
            vs.append((str(k) if k > 1 else '') + v[k if k > 1 else 0:])
        out.append('|'.join(vs))
    return out


# ---------------- close words for hard multiple choice ----------------
# RusVectores ruscorpora_upos_cbow_300_20_2019 (CC BY 4.0), raw/vec/m180/model.txt: lemma_UPOS vectors.
# For each word: up to 8 of its 40 nearest words of the same part of speech, leaving out any whose
# English meanings share a word with its own (near-synonyms would be unfair wrong answers).
VEC, VCACHE = f"{RAW}/vec/m180/model.txt", f"{RAW}/vec/subset.npz"
UPOS = {'n': 'NOUN', 'v': 'VERB', 'a': 'ADJ', 'o': 'ADV'}
near = {}
if os.path.exists(VEC):
    import numpy as np
    want = {f"{k[0]}_{UPOS[k[1]]}": k for k in keep}
    if os.path.exists(VCACHE) and os.path.getmtime(VCACHE) > os.path.getmtime(__file__):
        z = np.load(VCACHE, allow_pickle=False)
        toks, mat = list(z['toks']), z['mat']
    else:
        toks, rows_ = [], []
        with open(VEC, encoding='utf-8') as f:
            next(f)
            for line in f:
                t, _, rest = line.partition(' ')
                t = loose(t.rsplit('_', 1)[0]) + '_' + t.rsplit('_', 1)[-1]
                if t in want and t not in toks:
                    toks.append(t); rows_.append(np.array(rest.split(), dtype=np.float32))
        mat = np.vstack(rows_)
        np.savez(VCACHE, toks=np.array(toks), mat=mat)
    mat = mat / np.linalg.norm(mat, axis=1, keepdims=True)
    content = {k: set(normw(words[k]['en'].replace('‖', ','))) for k in keep}
    for pos in UPOS:
        ids = [i for i, t in enumerate(toks) if want.get(t, ('', ''))[1] == pos]
        if len(ids) < 10:
            continue
        keys = [want[toks[i]] for i in ids]
        M = mat[ids]
        for a in range(0, len(ids), 2000):
            sims = M[a:a + 2000] @ M.T
            top = np.argsort(-sims, axis=1)[:, 1:41]
            for r, row in enumerate(top):
                k = keys[a + r]
                rec = words[k]
                bad = content[k] | {'thing', 'make', 'get', 'go', 'come', 'have', 'one', 'person'}
                partners = {loose(x) for x in rec.get('partner', [])}
                out = []
                for j in row:
                    c = keys[j]
                    if c == k or c[0] in partners or content[c] & bad:
                        continue
                    out.append(c)
                    if len(out) == 8:
                        break
                near[k] = out
    print(f'close words: {len(near)} words')

data = {'n': [], 'v': [], 'a': [], 'o': [], 'lit': []}
def b36(n):
    s = ''
    while True:
        n, d = divmod(n, 36)
        s = '0123456789abcdefghijklmnopqrstuvwxyz'[d] + s
        if not n:
            return s


# ---------------- declension patterns (tools/declpat.py) ----------------
# A pattern is the endings and stress movement of a noun's 12 forms. The 47 commonest among the
# 1000 most frequent nouns make the "Patterns" game; each is named by the Zaliznyak index most of
# its nouns carry on Russian Wiktionary (raw/wikt/zaliznyak.json from tools/fetch_zaliznyak.py).
PAT_TOP, PAT_KEEP = 1000, 47
ncells = {k: [c.split('|') if c else [] for c in words[k]['forms']] for k in keep if k[1] == 'n' and words[k]['forms']}
pats, pat_of, pat_n = declpat.patterns([(k, c, words[k]['rank']) for k, c in ncells.items()], PAT_TOP, PAT_KEEP)
ZJ = f"{RAW}/wikt/zaliznyak.json"
zal = json.load(open(ZJ, encoding='utf-8')) if os.path.exists(ZJ) else {}
data['pat'] = []
for i, sg in enumerate(pats):
    members = sorted((words[k]['rank'], k) for k in ncells if pat_of[k] == i)
    labels, lab_of = {}, {}
    for r, k in members[:200]:
        raw = [ix for ix, kv in zal.get(words[k]['lemma'].replace("'", ''), [])]
        z, _ = declpat.choose_index(raw, ncells[k], words[k]['g'], words[k]['anim'])
        if z:
            lab_of[k] = re.sub(r'(м|ж|с)о\b', r'\1', declpat.short(z)).replace(', ё', '')
            labels[lab_of[k]] = labels.get(lab_of[k], 0) + 1
    lab = max(labels, key=labels.get) if labels else ''
    full_t = [k for r, k in members if '-' not in (declpat.signature(ncells[k]) or '-')] or [members[0][1]]
    model = next((k for k in full_t if lab_of.get(k) == lab), full_t[0])   # its own index is the label
    tot = sum(labels.values())
    alt = [l for l, n in sorted(labels.items(), key=lambda kv: -kv[1]) if l != lab and n >= 0.3 * tot]
    if alt:  # stem types that differ only in spelling share a pattern: 'м 3b/1b'
        lab += ''.join('/' + (l.split(' ', 1)[1] if l.split(' ')[0] == lab.split(' ')[0] else l) for l in alt)
    data['pat'].append([lab, index[model], pat_n.get(sg, 0)])
# exceptions: the top nouns no kept pattern covers, sorted into families (declpat.FAMILIES)
data['xf'] = [[t, n] for key, t, n in declpat.FAMILIES]
fam_no = {key: i for i, (key, t, n) in enumerate(declpat.FAMILIES)}
pat_g = [words[keep[p[1]]]['g'] for p in data['pat']]
pat_cells = [ncells[keep[p[1]]] for p in data['pat']]
exc_of = {}
top_n = sorted((words[k]['rank'], k) for k in keep if k[1] == 'n')[:PAT_TOP]
for r, k in top_n:
    if pat_of.get(k, -1) >= 0:
        continue
    w = words[k]
    raw = [ix for ix, kv in zal.get(w['lemma'].replace("'", ''), [])]
    cells = ncells.get(k)
    z, _ = declpat.choose_index(raw, cells, w['g'], w['anim'])
    if not cells:
        if not (z and z.get('type') == 0):
            continue
        w['forms'] = [w['lemma']] * 12  # indeclinable
        cells = [[w['lemma']]] * 12
    g = w['g'] or (z['gender'] if z else '')
    fam = declpat.family(w['lemma'], cells, z, g)
    near_p, diff = -1, []
    if fam not in ('indecl', 'adj', 'pl'):
        near_p, diff = declpat.nearest(cells, pat_cells, pat_g, g)
    regs = []
    if near_p >= 0:
        mc = ncells[keep[data['pat'][near_p][1]]]
        for i in diff:
            g = declpat.regular_form(cells, mc, i)
            if g and declpat.plain(g) not in {declpat.plain(v) for v in cells[i]}:
                regs.append([i, g])
    exc_of[k] = [fam_no[fam], near_p, sum(1 << i for i in diff), regs]
from collections import Counter as _C
print('exceptions:', len(exc_of), dict(_C(declpat.FAMILIES[v[0]][0] for v in exc_of.values())))
print('patterns:', len(pats), 'covering', sum(pat_n.get(p, 0) for p in pats), 'of', PAT_TOP, 'top nouns;',
      sum(1 for v in pat_of.values() if v >= 0), 'nouns in all')
print(' '.join(f"{p[0]}·{words[keep[p[1]]]['lemma']}" for p in data['pat']))

# ---------------- conjugation patterns (tools/conjpat.py) ----------------
# The same for verbs: the 40 commonest patterns of the 1000 most frequent verbs, labelled by the
# Zaliznyak verb index (raw/wikt/zaliznyak_v.json, from fetch_zaliznyak.py ... v); the rest of the
# top 1000 go into exception families. Cells: the infinitive + the 12 of the trainer; -ся taken off.
VPAT_TOP, VPAT_KEEP = 1000, 40
for k in keep:  # source slips: поддержива́ть with forms подде́рживаю…; отража́тл for отража́л
    if k[1] != 'v' or not words[k]['forms']:
        continue
    w = words[k]
    if re.search(r"ть'?$", w['lemma']):
        w['forms'] = [re.sub(r"т([лй])", r"\1", c) if re.search(r"[аеиоуяё]'?т[лй]", c) else c for c in w['forms']]
    fs = [v for c in w['forms'] if c for v in c.split('|')]
    ss = {declpat.stress_at(v) for v in fs}
    lst = declpat.stress_at(w['lemma'])
    if len(ss) == 1 and 0 <= min(ss) < lst and declpat.plain(w['lemma'])[:min(ss) + 1] == declpat.plain(fs[0])[:min(ss) + 1]:
        j = min(ss) + 1
        lp = declpat.plain(w['lemma'])
        w['lemma'] = lp[:j] + "'" + lp[j:]
vcells = {k: conjpat.cells_of(words[k]['lemma'], [c.split('|') if c else [] for c in words[k]['forms']])
          for k in keep if k[1] == 'v' and words[k]['forms'] and any(words[k]['forms'])}
vpats, vpat_of, vpat_n = conjpat.patterns([(k, c, words[k]['rank']) for k, c in vcells.items()], VPAT_TOP, VPAT_KEEP)
ZV = f"{RAW}/wikt/zaliznyak_v.json"
zalv = json.load(open(ZV, encoding='utf-8')) if os.path.exists(ZV) else {}
vz = lambda k: conjpat.choose_index([ix for ix, kv in zalv.get(words[k]['lemma'].replace("'", ''), [])], words[k].get('asp', ''))
data['vpat'] = []
for i, sg in enumerate(vpats):
    members = sorted((words[k]['rank'], k) for k in vcells if vpat_of[k] == i)
    labels, lab_of = {}, {}
    for r, k in members[:200]:
        z = vz(k)
        if z:
            lab_of[k] = conjpat.short(z)
            labels[lab_of[k]] = labels.get(lab_of[k], 0) + 1
    lab = max(labels, key=labels.get) if labels else ''
    full_t = [k for r, k in members if '-' not in (conjpat.signature(vcells[k]) or '-').split('.')] or [members[0][1]]
    plain_v = [k for k in full_t if not re.search(r"(ся|сь)'?$", words[k]['lemma'])] or full_t  # not reflexive
    model = next((k for k in plain_v if lab_of.get(k, lab) == lab), plain_v[0])
    tot = sum(labels.values())
    alt = [l for l, n in sorted(labels.items(), key=lambda kv: -kv[1]) if l != lab and n >= 0.3 * tot]
    lab += ''.join('/' + l for l in alt)
    data['vpat'].append([lab, index[model], vpat_n.get(sg, 0)])
vpat_cells = [vcells[keep[p[1]]] for p in data['vpat']]
data['vxf'] = [[t, n] for key, t, n in conjpat.FAMILIES]
vfam_no = {key: i for i, (key, t, n) in enumerate(conjpat.FAMILIES)}
vexc_of = {}
for r, k in sorted((words[k]['rank'], k) for k in vcells)[:VPAT_TOP]:
    if vpat_of.get(k, -1) >= 0:
        continue
    cells = vcells[k]
    fam = conjpat.family(words[k]['lemma'], cells, vz(k))
    near_p, diff = conjpat.nearest(conjpat.signature(cells), vpats)
    vexc_of[k] = [vfam_no[fam], near_p, sum(1 << (i - 1) for i in diff if i), []]  # trainer cells: no infinitive
print('verb patterns:', len(vpats), 'covering', sum(vpat_n.get(p, 0) for p in vpats), 'of', VPAT_TOP, 'top verbs;',
      sum(1 for v in vpat_of.values() if v >= 0), 'verbs in all; exceptions', len(vexc_of),
      dict(_C(conjpat.FAMILIES[v[0]][0] for v in vexc_of.values())))
print(' '.join(f"{p[0]}·{words[keep[p[1]]]['lemma']}" for p in data['vpat']))

for k in keep:
    r = words[k]
    f = pack(r['lemma'], r['forms'])
    nr = ','.join(b36(index[c]) for c in near.get(k, []))
    if r['pos'] == 'n':
        rec = [r['lemma'], r['en'], r['g'], r['anim'], f, r['rank'], nr, pat_of.get(k, -1)]
        if k in exc_of:
            rec.append(exc_of[k])
        data['n'].append(rec)
    elif r['pos'] == 'v':
        rec = [r['lemma'], r['en'], r['asp'], '|'.join(r['partner']), f, r['rank'], nr, vpat_of.get(k, -1)]
        if k in vexc_of:
            rec.append(vexc_of[k])
        data['v'].append(rec)
    elif r['pos'] == 'a':
        data['a'].append([r['lemma'], r['en'], f, r['rank'], nr])
    else:
        data['o'].append([r['lemma'], r['en'], r['rank'], nr])


def enc(keys):
    ids = sorted(index[k] for k in keys)
    return ','.join(b36(b - a) for a, b in zip([0] + ids, ids))


for wid, author, title, found, chapters in lit_sets:
    data['lit'].append([wid, author, title, enc(found), [[lab, enc(ks)] for lab, ks in chapters]])

js = 'const DATA=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n'
with open(f"{OUT}/data.js", 'w', encoding='utf-8') as f:
    f.write(js)
print({p: len(data[p]) for p in data}, 'full forms:', sum(1 for k in keep if words[k]['forms']),
      len(js.encode()) // 1024, 'KB')

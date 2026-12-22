"""Noun declension patterns: our own ending+stress signature, and Zaliznyak index parsing.

Forms are 12 cells (sg nom gen dat acc ins prep, pl nom gen dat acc ins prep), each a list of
variants with the stress marked by an apostrophe after the vowel (кни'га).
"""
import re

V = 'аеёиоуыэюя'
ENDINGS = sorted('ями ами ах ях ам ям ом ем ём ой ей ёй ою ею ёю ью ов ев ёв а я у ю е ё и ы о'.split(), key=len, reverse=True)
SCHEMES = ['a', 'b', 'c', 'd', 'e', 'f', "b'", "d'", "f'", "f''"]


def plain(f):
    return f.replace("'", '')


def stress_at(f):
    """Index (in the plain form) of the stressed vowel, or -1."""
    i = f.find("'")
    if i > 0:
        return i - 1
    p = plain(f)
    if 'ё' in p:
        return p.index('ё')
    vs = [i for i, c in enumerate(p) if c in V]
    return vs[0] if len(vs) == 1 else -1


def pick(c, i):
    """The ordinary variant of a cell: о са́де rather than в саду́, ча́я rather than ча́ю."""
    if not c:
        return ''
    if i == 5:
        return next((v for v in c if plain(v)[-1:] in 'еи'), c[0])
    if i == 1:
        return next((v for v in c if plain(v)[-1:] in 'аяыи'), c[0])
    return c[0]


def special(cells):
    """Second locative (в саду́) and partitive (ча́ю) where the table lists them."""
    out = []
    if cells and len(cells[5]) > 1 and any(plain(v)[-1:] in 'ую' and stress_at(v) == len(plain(v)) - 1 for v in cells[5]):
        out.append('П₂')
    if cells and len(cells[1]) > 1 and any(plain(v)[-1:] in 'ую' for v in cells[1]):
        out.append('Р₂')
    return out


def fits(partial, full):
    """A singular- or plural-only signature fits a full one when every present cell agrees."""
    a, b = partial.split('.'), full.split('.')
    return len(a) == len(b) and all(x == '-' or x == y or 'A' in (x, y) for x, y in zip(a, b))


def signature(cells):
    """Ending and stress of all 12 cells, relative to the shared stem.
    An accusative equal to the nominative or genitive is 'A' (so animate and inanimate nouns match),
    otherwise it keeps its own ending and stress (стену́ vs сте́ну, Zaliznyak's d / d').
    Spelling-rule variants count as one: и/ы everywhere, -ой/-ей and -ом/-ем in the instrumental singular."""
    fs = [pick(c, i) for i, c in enumerate(cells)]
    if len(fs) != 12 or not any(fs):
        return None
    pl = [plain(f) for f in fs]
    have = [x for i, x in enumerate(pl) if x and i not in (3, 9)]
    k = 0
    while all(len(x) > k and x[k] == have[0][k] for x in have):
        k += 1
    st0 = next((s for s in (stress_at(f) for f in fs if f) if 0 <= s < k), -1)  # stem stress seen anywhere
    CONS = 'бвгджзклмнпрстфхцчшщ'
    heads = {re.sub(r'^[ьъй]', '', x[k:])[:1] for x in pl if x}  # first stem-letter of other endings

    def fleeting(e):  # о́кон / окно́, де́вушек / девчо́нок, день / дня: the inserted vowel is one thing
        return len(e) >= 2 and e[0] in 'еоё' and e[1] in CONS and e[1] in heads and not e[1:].startswith(e[1] + e[1])
    out = []
    for i, (f, p) in enumerate(zip(fs, pl)):
        if not p:
            out.append(['-', '-'])
            continue
        if i in (3, 9) and p in (pl[i - 3], pl[i - 2]):
            out.append(['A', ''])
            continue
        e = p[k:]
        prev = p[k - 1] if k else ''
        e = e.replace('ы', 'и')  # лампы / книги / ночи: one spelling
        st = stress_at(f)
        if st < 0 and 0 <= st0 < k and p[:st0 + 1] == have[0][:st0 + 1]:
            st = st0  # an unmarked form (девчонки) keeps the dictionary form's stem stress
        if e:  # hard / soft spelling of one ending: ноча́м / частя́м (the stem shows which)
            e = {'я': 'а', 'ю': 'у'}.get(e[0], e[0]) + e[1:]
        if prev in 'жшчщц' and e[:1] == 'е' and len(e) > 1 and st < k:
            e = 'о' + e[1:]  # ту́чей / рабо́той
        fl = fleeting(p[k:])
        if fl:
            e = '*' + e[1:]
        e = re.sub(r'[бвгджзклмнпрстфхцчшщ]', 'C', e)
        e = re.sub(r'[ьъ](?=C)', '', e)  # письмо́ / окно́
        if st < 0:
            pos = '?'
        elif st >= k:
            pos = 'E'
        else:
            pos = sum(c in V for c in p[st:k])
        out.append([e, pos])
    ss = [p for e, p in out if isinstance(p, int)]
    m = min(ss) if ss else 0
    return '.'.join('-' if e == '-' else 'A' if e == 'A' else e + '/' + (('S' + str(p - m)) if isinstance(p, int) else p)
                    for e, p in out)


def on_ending(f, cell, gender):
    """True if the stress is on the ending, False if on the stem, None for a zero ending."""
    p = plain(f)
    if p and p[-1] not in V:
        return None
    if cell == 0 and gender == 'm' and p[-1:] in 'ой':  # nominative like герой is a zero ending
        return None
    st = stress_at(f)
    if st < 0:
        return None
    for e in ENDINGS:
        if p.endswith(e) and len(p) > len(e):
            return st >= len(p) - len(e)
    return None


def scheme(cells, gender, animate):
    """Zaliznyak stress scheme that fits the forms, or None."""
    obs = [None if not c else on_ending(c[0], i % 6, gender) for i, c in enumerate(cells)]
    # cell: 0 nom 1 gen 2 dat 3 acc 4 ins 5 prep; +6 plural
    def want(s):
        sg, pl = [None] * 6, [None] * 6
        base = s.rstrip("'")
        if base == 'a': sg, pl = [0] * 6, [0] * 6
        if base == 'b': sg, pl = [1] * 6, [1] * 6
        if base == 'c': sg, pl = [0] * 6, [1] * 6
        if base == 'd': sg, pl = [1] * 6, [0] * 6
        if base == 'e': sg, pl = [0] * 6, [1] * 6
        if base == 'f': sg, pl = [1] * 6, [1] * 6
        if base in 'ef':
            pl[0] = 0
            pl[3] = 1 if animate else 0
        if s == "b'": sg[4] = 0
        if s == "d'": sg[3] = 0
        if s == "f'": sg[3] = 0
        if s == "f''": sg[4] = 0
        return sg + pl
    fits = []
    for s in SCHEMES:
        w = want(s)
        if all(o is None or bool(o) == bool(x) for o, x in zip(obs, w)):
            fits.append(s)
    return fits[0] if fits else None


GEN = {'м': 'm', 'мо': 'm', 'ж': 'f', 'жо': 'f', 'с': 'n', 'со': 'n', 'мо-жо': 'mf',
       'm': 'm', 'f': 'f', 'n': 'n'}


def parse_index(ix):
    """'м 1e // 1c①, П₂(в)' -> dict(gender, type, star, circ, stress, marks, extra, raw); None if unusable."""
    raw = ix
    ix = re.sub(r'<!--.*?-->', '', ix).strip()
    old = re.match(r'^(m|f|n|mf)\s+(a|ina|una|a-[^\s]+)\s*(.*)$', ix)  # {{сущ ru m ina 3*a}}
    if old:
        g, anim, rest = old.group(1), old.group(2).startswith('a'), old.group(3)
    else:
        m = re.match(r'^(мн\.\s*)?<?\s*(мо-жо|мо|жо|со|м|ж|с)(?://(?:мо|жо|со|м|ж|с))?\s*,?\s*(.*)$', ix)
        if not m:
            return None
        g, rest = m.group(2), m.group(3)
        anim = g in ('мо', 'жо', 'со', 'мо-жо')
    rest = rest.split('//')[0].strip()
    extra = re.findall(r'[ПР]₂|[ПР]2|\bМ\b', raw)
    rest = re.sub(r',.*$', '', rest).strip(' >')
    if re.match(r'^[<(]?\s*п\b', rest):
        return dict(gender=GEN.get(g, g), anim=anim, type='adj', star=False, deg=False, circ='',
                    stress=re.sub(r'[^ab]', '', rest.split()[-1])[:1] or 'a', yo='ё' in raw, extra=extra, raw=raw)
    m = re.match(r"^(\d)(\*?)(°?)\s*([abcdef]?)\s*(['′″\"]{0,2})(\^*)\s*((?:\(\d\)|[①②③]|\(\(\d\)\))*)", rest)
    if not m:
        return None
    t, star, deg, st, prime, hat, circ = m.groups()
    prime = prime.replace('′', "'").replace('″', "''").replace('"', "''")
    circ = ''.join('①②③'[int(x) - 1] for x in re.findall(r'\d', circ)) + ''.join(re.findall(r'[①②③]', circ))
    return dict(gender=GEN.get(g, g), anim=anim, type=int(t), star=bool(star), deg=bool(deg), circ=circ,
                stress=(st + prime) if st else ('' if t == '0' else 'a'), yo=bool(re.search(r'\bё\b', raw)),
                extra=sorted(set(x.replace('2', '₂') for x in extra)), raw=raw)


def short(z):
    """Zaliznyak-style index text: 'ж 3*a', 'с 8°c, ё', 'м 1c①'."""
    g = {'m': 'м', 'f': 'ж', 'n': 'с', 'mf': 'мж'}[z['gender']] + ('о' if z['anim'] and z['gender'] != 'mf' else '')
    if z['type'] == 'adj':
        return f"{g} <п {z['stress']}>"
    s = f"{g} {z['type']}{'*' if z['star'] else ''}{'°' if z['deg'] else ''}{z['stress']}{z['circ']}"
    return s + (', ё' if z['yo'] else '')


def choose_index(raw_indices, cells, gender, animate):
    """Of a Wiktionary page's indices (homonyms), the one whose stress scheme fits the forms."""
    cands = [z for z in (parse_index(ix) for ix in raw_indices) if z]
    ours = scheme(cells, gender, animate) if cells and any(cells) else None
    for test in (lambda z: z['stress'] == ours and z['gender'] in (gender, 'mf'),
                 lambda z: z['stress'] == ours,
                 lambda z: z['gender'] == gender,
                 lambda z: True):
        z = next((z for z in cands if test(z)), None)
        if z:
            return z, ours
    return None, ours


def patterns(nouns, top=1000, keep=47):
    """nouns: [(key, cells, rank)]. Patterns = the commonest signatures among the `top` most frequent
    nouns (singular-/plural-only tables join the full pattern they fit). Returns (list of signatures,
    {key: pattern number or -1} for every noun)."""
    sig = {k: signature(c) for k, c, r in nouns}
    ranked = sorted((r, k) for k, c, r in nouns if sig[k])[:top]
    full = {}
    for r, k in ranked:
        if '-' not in sig[k]:
            full[sig[k]] = full.get(sig[k], 0) + 1
    order = sorted(full, key=lambda x: -full[x])

    def place(x):
        if not x:
            return None
        if '-' not in x:
            return x
        return next((f for f in order if fits(x, f)), x)
    count = {}
    for r, k in ranked:
        p = place(sig[k])
        count[p] = count.get(p, 0) + 1
    pats = sorted(count, key=lambda x: -count[x])[:keep]
    num = {p: i for i, p in enumerate(pats)}
    out = {}
    for k, c, r in nouns:
        x = sig[k]
        if not x:
            out[k] = -1
        elif '-' not in x:
            out[k] = num.get(x, -1)
        else:  # partial table: the commonest kept pattern it fits
            out[k] = next((num[p] for p in pats if fits(x, p)), -1)
    return pats, out, count


# ---------------- exceptions: common nouns outside the kept patterns ----------------
FAMILIES = [  # key, title, note (in the order the rules are tried)
    ('indecl', 'Несклоняемые', 'The same form in every case and number: кофе, такси, леди. Mostly loanwords ending in a vowel.'),
    ('adj', 'Склоняются как прилагательные', 'Former adjectives keep adjective endings: больной → больного, ванная → ванной, данные → данных.'),
    ('pl', 'Только множественное число', 'No singular at all: деньги, похороны.'),
    ('supp', 'Другая основа во мн. ч.', 'The plural (or some of it) has another stem or is another word: человек → люди, ребёнок → дети, год → лет, ухо → уши.'),
    ('er', 'Мать и дочь: -ер-', '-ер- appears everywhere except nom./acc. singular: матери, дочерью, дочерей; instr. pl. дочерьми.'),
    ('in', '-ин исчезает во мн. ч.', 'The singular suffix -ин drops in the plural: гражданин → граждане, господин → господа, хозяин → хозяева.'),
    ('ya', 'Мн. ч. на -ья', 'Plural in -ья, gen. pl. -ей or -ьев: друг → друзья, сын → сыновья, лист → листья, дерево → деревья.'),
    ('soft', 'Мягкое мн. ч.', 'A hard singular with a soft plural: сосед → соседи, соседям; колено → колени, коленям.'),
    ('zero', 'Род. мн. без окончания', 'Gen. pl. equals the nom. sg.: много раз, пара глаз, пять солдат, волос.'),
    ('yo', 'е → ё во мн. ч.', 'A stressed ё appears in the plural: жена → жёны, сестра → сёстры, звезда → звёзды, стекло → стёкла.'),
    ('fleet', 'Беглый гласный, редкая схема', 'A vowel drops or appears (угол → угла, сердце → сердец, кухня → кухонь), with a less common set of endings or stress.'),
    ('stress', 'Особое ударение', 'Ordinary endings with an unusual stress move: земля → землю, гость → гостей, плечо → плечи.'),
    ('other', 'Прочее', 'One of a kind.'),
]


OVERRIDE = {'ухо': 'supp', 'дружище': 'other', 'господь': 'other'}


def family(lemma, cells, z, gender):
    """Which exception family a noun belongs to (key from FAMILIES)."""
    if z and z.get('type') == 0:
        return 'indecl'
    fs = [plain(pick(c, i)) for i, c in enumerate(cells)] if cells else [''] * 12
    lem = plain(lemma)
    if (z and z.get('type') == 'adj') or (re.search(r'(ой|ый|ий|ая|яя|ое|ее|ые|ие)$', fs[0] or fs[6])
                                          and re.search(r'(ого|его|ой|ей|ых|их)$', fs[1] or fs[7])):
        return 'adj'
    if lem in OVERRIDE:
        return OVERRIDE[lem]
    if not any(fs[:6]):
        return 'pl'
    if not any(fs[6:]):
        return 'other'
    yo = lambda x: x.replace('ё', 'е')
    if any(x and yo(x[:1]) != yo(lem[:1]) for x in fs[6:]):
        return 'supp'
    if 'ер' in fs[1] and 'ер' not in fs[0]:
        return 'er'
    if lem.endswith('ин') and not fs[6].endswith(('ины', 'ини')):
        return 'in'
    if fs[6].endswith('ья') and not lem.endswith(('ья', 'ье', 'ьё')):
        return 'ya'
    if 'ё' in fs[6][:len(lem) - 1] and 'ё' not in lem:
        return 'yo'
    if gender == 'm' and fs[7] == lem and lem[-1:] not in V + 'ьй':
        return 'zero'
    if fs[8].endswith('ям') and fs[2].endswith('у'):
        return 'soft'
    if (z and z.get('star')) or '*' in (signature(cells) or ''):
        return 'fleet'
    return 'stress'


def nearest(word_cells, models, genders, gender):
    """(pattern number, [cells that differ]) of the kept pattern whose model the noun follows best:
    the noun's naive forms after each model (regular_form) compared with its real ones."""
    best = None
    for n, mc in enumerate(models):
        if genders[n] != gender:
            continue
        diff, bad = [], 0
        for i in range(12):
            if not word_cells[i]:
                continue
            g = regular_form(word_cells, mc, i)
            real = word_cells[i]
            if not g:
                diff.append(i); bad += 2
            elif plain(g) not in {plain(v) for v in real}:
                diff.append(i); bad += 2
            elif g not in real and stress_at(g) != stress_at(real[0]):
                diff.append(i); bad += 1
        if best is None or (bad, n) < best[0]:
            best = ((bad, n), n, diff)
    return (best[1], best[2]) if best else (-1, [])


def spell(f):
    """Russian spelling rules on a made-up form: no ы/я/ю after г к х ж ш ч щ (ц: no я/ю),
    unstressed о after ж ш ч щ ц becomes е."""
    f = re.sub(r"([гкхжшчщ])ы", r"\1и", f)
    f = re.sub(r"([гкхжшчщц])я", r"\1а", f)
    f = re.sub(r"([гкхжшчщц])ю", r"\1у", f)
    return re.sub(r"([жшчщц])о(?!')", r"\1е", f)


def regular_form(word_cells, model_cells, i):
    """What cell i of a noun would be if it simply followed the model: the noun's stem (from the
    dictionary form in nom./acc. sg., from its gen. sg. elsewhere, so угол → угл-) plus the model's
    ending, stressed like the model's ending or the noun's stem. A distractor for the exceptions
    game, not a real form; '' when it cannot be made."""
    def stem(f):
        p = plain(f)
        return p[:-1] if p[-1:] in 'аяоеьйёиы' else p
    if not model_cells[i] or not model_cells[0] or not model_cells[1]:
        return ''
    src = 0 if i in (0, 3) or not word_cells[1] else 1
    if not word_cells[src]:
        return ''
    wf, mf, m = pick(word_cells[src], src), pick(model_cells[src], src), pick(model_cells[i], i)
    if src == 0 and plain(m) == plain(pick(model_cells[0], 0)):
        return wf  # nominative (or accusative like it)
    ws, ms = stem(wf), stem(mf)
    if not plain(m).startswith(ms):
        return ''
    end = plain(m)[len(ms):]
    st = stress_at(m)
    if st >= len(ms) and end:
        j = st - len(ms)
        return spell(ws + end[:j + 1] + "'" + end[j + 1:])
    s0 = stress_at(wf)
    if not (0 <= s0 < len(ws) and ws[s0] in V):
        s0 = stress_at(pick(word_cells[0], 0)) if word_cells[0] else -1
    if not (0 <= s0 < len(ws) and ws[s0] in V):
        vs = [j for j, c in enumerate(ws) if c in V]
        s0 = vs[-1] if vs else -1
    if s0 < 0:
        return spell(ws + end)
    return spell(ws[:s0 + 1] + "'" + ws[s0 + 1:] + end)

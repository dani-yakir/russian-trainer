"""Verb conjugation patterns: our own ending+stress signature, and Zaliznyak verb index parsing.

A verb is 13 cells: the infinitive, then the 12 cells of data.js (present/future я ты он мы вы они,
past м ж с мн, imperative ед мн), each a list of variants with the stress marked by an apostrophe.
-ся / -сь are taken off first: reflexive verbs conjugate like the plain ones.
"""
import re
from declpat import V, plain, stress_at

CONS = 'бвгджзклмнпрстфхцчшщ'
LABIAL = 'бпвмф'
CELLS = ['инф.', 'я', 'ты', 'он', 'мы', 'вы', 'они', 'прош. м', 'прош. ж', 'прош. с', 'прош. мн', 'пов. ед', 'пов. мн']


def unrefl(f):
    """Take -ся / -сь (and a stress mark on them, нача́лся́) off a form."""
    return re.sub(r"(ся|сь)'?$", '', f) if len(plain(f)) > 4 else f


def cells_of(lemma, forms):
    """[infinitive] + 12 cells, reflexive endings removed, first variant first."""
    if not re.search(r"(ся|сь)'?$", lemma):  # брось is not reflexive
        return [[lemma]] + [list(c) if c else [] for c in forms]
    return [[unrefl(lemma)]] + [[unrefl(v) for v in c] if c else [] for c in forms]


def lead(s):
    """The stem consonants a remainder starts with (only if a vowel follows: -ть, -л are suffixes)."""
    m = re.match(f'([{CONS}]+)ь?[{V}]', s)
    return m.group(1) if m else ''


def signature(cells):
    """Ending and stress of the 13 cells relative to the shared stem. Consonants at the stem edge
    belong to the stem, changed or not (пиш-у / пис-ать, хож-у / ход-ить, любл-ю / люб-ить: the
    change is predictable from the consonant, as in Zaliznyak's index). Other consonants in endings
    are C; ё/е, я/а, ю/у, ы/и are one. Stress: S<n> on the stem (syllables from the edge), E<n> on
    the ending's n-th vowel."""
    fs = [c[0] if c else '' for c in cells]
    if len(fs) != 13 or not fs[0] or not any(fs[1:]):
        return None
    pl = [plain(f) for f in fs]
    have = [x for x in pl if x]
    k = 0
    while all(len(x) > k and x[k] == have[0][k] for x in have):
        k += 1
    st0 = next((s for s in (stress_at(f) for f in fs if f) if 0 <= s < k), -1)
    inf_lead = lead(pl[0][k:])
    out = []
    for f, p in zip(fs, pl):
        if not p:
            out.append('-')
            continue
        e = p[k:]
        st = stress_at(f)
        if st < 0 and 0 <= st0 < k:
            st = st0
        ld = inf_lead if inf_lead and e.startswith(inf_lead) else lead(e)
        kk = k + len(ld)  # where this form's ending starts (отве́ть: т is the stem's)
        e = p[kk:]
        e = e.replace('ё', 'е').replace('ы', 'и')
        if e and e[0] in 'яю':
            e = {'я': 'а', 'ю': 'у'}[e[0]] + e[1:]
        e = re.sub(f'[{CONS}]', 'C', e)
        if st < 0:
            pos = '?'
        elif st >= kk:
            pos = 'E' + str(sum(c in V for c in p[kk:st]))
        else:
            pos = sum(c in V for c in p[st:kk])
        out.append([e, pos])
    ss = [x[1] for x in out if x != '-' and isinstance(x[1], int)]
    m = min(ss) if ss else 0
    return '.'.join('-' if x == '-' else x[0] + '/' + (('S' + str(x[1] - m)) if isinstance(x[1], int) else x[1])
                    for x in out)


def fits(partial, full):
    a, b = partial.split('.'), full.split('.')
    return len(a) == len(b) and all(x == '-' or x == y for x, y in zip(a, b))


def patterns(verbs, top=1000, keep=40):
    """verbs: [(key, cells, rank)] -> (kept signatures, {key: pattern number or -1}, {signature: count})."""
    sig = {k: signature(c) for k, c, r in verbs}
    ranked = sorted((r, k) for k, c, r in verbs if sig[k])[:top]
    full = {}
    for r, k in ranked:
        if '-' not in sig[k].split('.'):
            full[sig[k]] = full.get(sig[k], 0) + 1
    order = sorted(full, key=lambda x: -full[x])

    def place(x):
        if '-' not in x.split('.'):
            return x
        return next((f for f in order if fits(x, f)), x)
    count = {}
    for r, k in ranked:
        p = place(sig[k])
        count[p] = count.get(p, 0) + 1
    pats = sorted(count, key=lambda x: -count[x])[:keep]
    num = {p: i for i, p in enumerate(pats)}
    out = {}
    for k, c, r in verbs:
        x = sig[k]
        out[k] = -1 if not x else num.get(place(x), -1) if '-' in x.split('.') else num.get(x, -1)
    return pats, out, count


# ---------------- Zaliznyak verb index ----------------
def parse_index(ix):
    """'6c', '1aСВ', '4b', '6°b/c', '^b/b(9)', '14b/c', '3°a(6)' ->
    dict(type 1-16 or 0 for irregular, star, deg, stress 'b/c' (present/past), marks, aspect, raw)."""
    raw = ix
    s = re.sub(r'<!--.*?-->', '', ix)
    asp = 'p' if re.search(r'СВ', s) and not re.search(r'НСВ', s) else 'i' if 'НСВ' in s else ''
    s = re.sub(r'(НСВ|СВ)(-ПЕ|-НП)?', '', s).strip()
    m = re.match(r"^(\^|\d{1,2})?(\*?)(°?)\s*([abc]['′″\"]{0,2})?(?:/([abc]['′″\"]{0,2}))?\s*((?:\(\d+\)|[①-⑨])*)", s)
    if not m or not (m.group(1) or m.group(4)):
        return None
    t, star, deg, st, past, marks = m.groups()
    norm = lambda x: (x or '').replace('′', "'").replace('″', "''").replace('"', "''")
    st, past = norm(st), norm(past)
    return dict(type=0 if (t or '^') == '^' else int(t), star=bool(star), deg=bool(deg),
                stress=st + ('/' + past if past else ''), marks=''.join(re.findall(r'\d+', marks)), asp=asp, raw=raw)


def short(z):
    """'6c', '4b', '7b/b', 'особ. b/b' (irregular), with ° and *."""
    if z['type'] == 0:
        return 'особ. ' + z['stress'] if z['stress'] else 'особ.'
    return f"{z['type']}{'*' if z['star'] else ''}{'°' if z['deg'] else ''}{z['stress']}"


def choose_index(raw_indices, asp):
    """The Wiktionary index for a verb: the first that parses, preferring the verb's own aspect."""
    zs = [z for z in (parse_index(ix) for ix in raw_indices) if z]
    return next((z for z in zs if z['asp'] == asp), zs[0] if zs else None)


# ---------------- exceptions: common verbs outside the kept patterns ----------------
FAMILIES = [  # key, title, note
    ('vy', 'Приставка вы́-', 'Perfective вы́- always takes the stress, whatever the verb without it does: вы́йти, вы́йду, вы́шел; вы́брать, вы́беру; вы́пить, вы́пью.'),
    ('irreg', 'Особое спряжение', 'Verbs that follow no type: быть → буду; есть → ем, ешь, ест, едим; дать → дам, дашь, даст, дадим; ехать → еду; идти → иду, шёл.'),
    ('ti', 'На -ти, -сть, -чь', 'The infinitive hides the stem consonant: нести → несу, вести → веду, класть → кладу, мочь → могу, лечь → лягу. Past often has no -л: нёс, мог.'),
    ('nu', '-нуть без -ну- в прошедшем', 'исчезнуть → исчезну, but исчез, исчезла; привыкнуть → привык.'),
    ('ere', '-ереть', 'умереть → умру, умрёшь; past у́мер, умерла́; запереть → запру, за́пер.'),
    ('nyat', '-ять / -ать с -н-, -м-', 'An н or м appears in the present: понять → пойму, начать → начну, взять → возьму, снять → сниму.'),
    ('bit', 'бить, пить, лить, шить', 'The root vowel drops in the present: бить → бью, бьёшь; пить → пью, пей!'),
    ('yt', 'открыть, мыть, петь: -ой-', 'открыть → открою, мыть → мою, петь → пою, дуть → дую.'),
    ('vst', 'Вставной согласный', 'A consonant appears in the present: стать → стану, одеть → одену, жить → живу, плыть → плыву.'),
    ('brat', 'Беглый гласный в основе', 'The present loses or changes the root vowel: брать → беру, звать → зову, ждать → жду, рвать → рву.'),
    ('olot', '-олоть, -ороть', 'колоть → колю, ко́лешь; бороться → борюсь, бо́решься.'),
    ('rare', 'Редкая разновидность частого типа', 'A common type with a less common stress move, imperative or consonant change.'),
]


def family(lemma, cells, z):
    inf = plain(lemma)
    inf = re.sub(r'(ся|сь)$', '', inf)
    t = z['type'] if z else None
    if lemma.startswith("вы'"):
        return 'vy'
    if t == 0:
        return 'irreg'
    if t in (7, 8) or (t is None and re.search(r'(ти|сть|зть|чь)$', inf)):
        return 'ti'
    if (t == 3 and z['deg']) or (t is None and inf.endswith('нуть') and cells[7] and not plain(cells[7][0]).endswith('л')):
        return 'nu'
    if t == 9 or (t is None and inf.endswith('ереть')):
        return 'ere'
    return {14: 'nyat', 11: 'bit', 12: 'yt', 15: 'vst', 16: 'vst', 10: 'olot'}.get(t) or \
        ('brat' if t == 6 and z['deg'] else 'rare')


def nearest(sig, pats):
    """(pattern number, [cells whose ending or stress differ]) of the kept pattern closest to a signature."""
    if not sig:
        return -1, []
    a = sig.split('.')
    best = None
    for n, p in enumerate(pats):
        diff = [i for i, (x, y) in enumerate(zip(a, p.split('.'))) if x != '-' and x != y]
        if best is None or (len(diff), n) < best[0]:
            best = ((len(diff), n), n, diff)
    return best[1], best[2]

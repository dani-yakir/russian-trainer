"""Chapters of a Wikisource work, from the pages saved by tools/fetch_lit_pages.py.

chapters(pages) -> [(label, text), ...] in reading order, or [] when no edition splits cleanly.
A work on Wikisource often holds several editions (pre-1918 spelling, drafts, collected works).
One modern edition is chosen: one made of chapter pages if there is one, else the longest single
page that splits at its headings. Notes, commentary and contents sections are cut out.
Labels nest with ' · ' ('Часть 1 · III'), which the trainer shows as groups.
"""
import re

JUNK = re.compile(r'примечани|комментари|оглавлени|содержани|см\.?\s*также|редакци|орфограф|ссылки|экранизац|'
                  r'источник|вариант|действующие лица|лица:|характеры и костюмы|замечания для|пропущенн|приложени|'
                  r'список|библиограф|автограф|\(Стр\.', re.I)
EDITION = re.compile(r'\((СО|ВТ|ДО)\)|\b1[89]\d\d\b|Версия|ПСС|^СС\b|^СО$|^ДО$')
SKIP_ED = re.compile(r'\(ДО\)|Версия \d|Черновая|Ранняя', re.I)
ORD = {'перв': 1, 'втор': 2, 'трет': 3, 'четв': 4, 'пят': 5, 'шест': 6, 'седьм': 7, 'восьм': 8,
       'девят': 9, 'десят': 10, 'одиннадцат': 11, 'двенадцат': 12, 'тринадцат': 13, 'четырнадцат': 14,
       'пятнадцат': 15, 'шестнадцат': 16, 'семнадцат': 17, 'восемнадцат': 18, 'девятнадцат': 19, 'двадцат': 20}
ORD = dict(sorted(ORD.items(), key=lambda kv: -len(kv[0])))  # 'пятнадцат' before 'пят'
BIG = re.compile(r'^(действие|акт|часть|книга|том)\s+\S', re.I)
HEAD = re.compile(r'^\s*(={2,6})\s*(.*?)\s*\1\s*$')
MIN_UNIT = 1200       # characters: shorter pieces join the one before
SUBSPLIT_AVG = 4000   # split a chapter page further only if its sections average this much


def label(h):
    h = re.sub(r'<sup>.*?</sup>|<ref.*?</ref>', '', h)
    h = re.sub(r'\{\{roman\|(\d+)\}\}', lambda m: roman(int(m.group(1))), h)
    h = re.sub(r'\{\{[^|}]*\|([^}]*)\}\}', r'\1', h)
    h = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', h)
    h = re.sub(r'<br\s*/?>', ' ', h)
    h = re.sub(r'<[^>]+>|\'{2,}|[«»]', '', h)
    h = re.sub(r'\s+', ' ', h).strip(' .')
    if h.isupper() and len(h) > 4:
        h = h[:1] + h[1:].lower()
    h = re.sub(r'\b[ivxlc]+\b', lambda m: m.group(0).upper(), h, flags=re.I)  # roman numerals
    words = h.split(' ')
    if len(words) >= 2:  # 'Часть первая' -> 'Часть 1', 'Глава вторая. Таинственный' -> 'Глава 2. Таинственный'
        for k, n in ORD.items():
            if words[1].lower().startswith(k):
                words[1] = str(n) + (words[1][-1] if words[1][-1] in '.,' else '')
                break
    h = ' '.join(words)
    h = re.sub(r'^Глава\s+', '', h)
    h = re.sub(r'^Запись\s+(\d+)\S*', r'Запись \1', h)
    return h[:40].rstrip() or '…'


def roman(n):
    out = ''
    for v, s in ((10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
        while n >= v:
            out += s
            n -= v
    return out


def cyr(t):
    return len(re.findall(r'[а-яё]', t.lower()))


def old_spelling(t):
    return t.count('ѣ') + t.count('і') > 0.002 * max(1, cyr(t))


def sections(text):
    """[(level, heading or None, body)] split at every wiki heading."""
    out, level, head, buf = [], 0, None, []
    for line in text.splitlines():
        m = HEAD.match(line)
        if m:
            out.append((level, head, '\n'.join(buf)))
            level, head, buf = len(m.group(1)), m.group(2), []
        else:
            buf.append(line)
    out.append((level, head, '\n'.join(buf)))
    return out


def drop_junk(text):
    """Remove sections under junk headings (until the next heading at the same or a higher level)."""
    keep, cut = [], None
    for level, head, body in sections(text):
        if cut is not None and (level > cut or level == cut and head and re.fullmatch(r'\d+', label(head))):
            continue  # inside the notes; numbered sections right after notes are commentary
        cut = None
        if head and JUNK.search(label(head)):
            cut = level
            continue
        keep.append(((('=' * level) + ' ' + head + ' ' + '=' * level) if head else '') + '\n' + body)
    return '\n'.join(keep)


def split_heads(text, prefix, avg_needed):
    """Split at the shallowest heading level with 2+ substantial sections, recursively."""
    secs = sections(text)
    levels = sorted({lv for lv, h, b in secs if h})
    # 'Действие 2', 'Часть 3'... mark a division whatever their heading level
    named = [h for lv, h, b in secs if h and BIG.match(label(h))]
    tries = (['big'] if len(named) >= 2 else []) + levels
    for lv in tries:
        parts, cur = [], None
        lead = []
        for level, head, body in secs:
            if head and (level == lv if lv != 'big' else bool(BIG.match(label(head)))):
                cur = [label(head), [body]]
                parts.append(cur)
            elif cur is None:
                lead.append(body if not head else head + '\n' + body)
            else:
                cur[1].append(('=' * level + head + '=' * level + '\n' if head else '') + body)
        parts = [(l, '\n'.join(b)) for l, b in parts]
        big = [p for p in parts if cyr(p[1]) >= MIN_UNIT]
        if len(big) < 2 or sum(cyr(p[1]) for p in parts) / len(parts) < avg_needed:
            continue
        out = []
        lead_t = '\n'.join(lead)
        if cyr(lead_t) >= MIN_UNIT:
            out.append((prefix + ['Начало'], lead_t))
        elif parts:
            parts[0] = (parts[0][0], lead_t + '\n' + parts[0][1])
        for l, body in parts:
            sub = split_heads(body, prefix + [l], SUBSPLIT_AVG)
            out += sub or [(prefix + [l], body)]
        return out
    return []


def merge_small(units):
    out = []
    for lab, t in units:
        if out and (cyr(t) < MIN_UNIT or not re.search(r'\w', lab[-1])):
            out[-1] = (out[-1][0], out[-1][1] + '\n' + t)
        elif cyr(t) > 0:
            out.append((lab, t))
    if len(out) > 1 and cyr(out[0][1]) < MIN_UNIT:
        out[1] = (out[1][0], out[0][1] + '\n' + out[1][1])
        out.pop(0)
    return out


def chapters(pages):
    pages = [(t, drop_junk(x)) for t, x in pages]
    kids = {}
    for t, x in pages:
        if '/' in t:
            kids.setdefault(t.split('/')[0], []).append((t, x))
    cands = []  # (prefers chapter pages, characters, units)
    # editions made of chapter pages: a top-level page with subpages, or the root's own subpages
    # the root's own edition: every leaf page not under an edition-named page ('Часть I/Глава II' too)
    tops = [(t, x) for t, x in pages if t and t not in kids and not EDITION.search(t.split('/')[0])
            and not any(q.startswith(t + '/') for q, _ in pages)]
    root = next((x for t, x in pages if t == ''), '')
    pos = {t: root.find(t.split('/')[0]) for t, _ in tops}
    if sum(v >= 0 for v in pos.values()) * 2 >= len(tops):  # contents page lists them as headings
        tops.sort(key=lambda p: pos[p[0]] if pos[p[0]] >= 0 else 1 << 30)
    groups = [(e, ps) for e, ps in kids.items() if EDITION.search(e) and not SKIP_ED.search(e)]
    if len(tops) >= 2:
        groups.append(('', tops))
    for ed, ps in groups:
        if any(old_spelling(x) for _, x in ps):
            continue
        units = []
        for t, x in ps:
            lab = [label(p) for p in (t[len(ed):].strip('/').split('/') if ed else t.split('/'))]
            units += split_heads(x, lab, SUBSPLIT_AVG) or [(lab, x)]
        units = merge_small(units)
        if len(units) >= 2:
            cands.append((1, sum(cyr(x) for _, x in units), units))
    # single-page editions split at headings
    for t, x in pages:
        if t in kids or SKIP_ED.search(t) and not t.startswith('Версия') or old_spelling(x):
            continue
        units = merge_small(split_heads(x, [], 1500))
        if len(units) >= 2:
            cands.append((0, sum(cyr(x) for _, x in units), units))
    if not cands:
        return []
    longest = max(c[1] for c in cands)
    cands = [c for c in cands if c[1] >= 0.5 * longest] or cands
    best_c = max(cands, key=lambda c: (c[0], c[1]))
    if best_c[1] < 0.3 * max(cyr(x) for _, x in pages):  # chapter pages hold only a sliver of the text
        return []
    best = best_c[2]
    # labels: drop a common leading part ('Том 1' everywhere adds nothing)
    out, seen = [], set()
    for lab, t in best:
        key = re.sub(r'\W+', '', t)[:400]
        if key in seen:
            continue
        seen.add(key)
        out.append((' · '.join(lab[-3:]), t))
    return out

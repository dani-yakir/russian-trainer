"""Download the works of lit_works.json from ru.wikisource.org page by page, in reading order.

Run with:  python -I tools/fetch_lit_pages.py lit_works.json raw/lit/pages
Writes raw/lit/pages/<id>.json: [[page title, cleaned wikitext], ...]. The order follows the
links on each page (the table of contents), depth first, so build_data.py can split chapters.
Notes, commentary and pre-1918 editions are left out. Existing files are kept.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8")

CONF, OUT = sys.argv[1], sys.argv[2]
API = 'https://ru.wikisource.org/w/api.php'
UA = {'User-Agent': 'rus-trainer-script/0.2 (personal study tool)'}
SKIP = re.compile(r'(Примечани|Комментари|Список редакций|/ДО\b|ДО$|Варианты|Дореформ|Приложени|Черновы|Редакци)', re.I)


def api(**p):
    p.update(format='json', formatversion=2, maxlag=5)
    data = urllib.parse.urlencode(p).encode()
    for attempt in range(8):
        time.sleep(1.2)
        try:
            with urllib.request.urlopen(urllib.request.Request(API, data=data, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception as e:
            print('  retry', e)
            time.sleep(20 * (attempt + 1))
    raise RuntimeError('API failed')


def resolve(title):
    r = api(action='query', titles=title, redirects=1)
    pg = r['query']['pages'][0]
    if not pg.get('missing'):
        return pg['title']
    author = title[title.rfind('(') + 1:-1] if '(' in title else ''
    s = api(action='query', list='search', srsearch=title, srlimit=10)
    for hit in s['query']['search']:
        name = title.split(' (')[0].replace('ё', 'е')
        if author and hit['title'].replace('ё', 'е') == f'{name} ({author})':
            return hit['title']
    return None


def subpages(root):
    out, cont = [], {}
    while True:
        r = api(action='query', list='allpages', apprefix=root + '/', aplimit=500, **cont)
        out += [p['title'] for p in r['query']['allpages']]
        if 'continue' not in r:
            return out
        cont = {'apcontinue': r['continue']['apcontinue']}


def contents(titles):
    got = {}
    for i in range(0, len(titles), 20):
        r = api(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(titles[i:i + 20]))
        for pg in r['query']['pages']:
            if 'revisions' in pg:
                got[pg['title']] = pg['revisions'][0]['slots']['main']['content']
    return got


def links(text, page):
    """Subpage titles linked from a page, in order of appearance."""
    out = []
    for m in re.finditer(r'\[\[([^\]|#]+)', text):
        t = m.group(1).strip()
        if t.startswith('../'):
            base = page.rsplit('/', 1)[0]
            t = base + '/' + t[3:]
        elif t.startswith('/'):
            t = page + t
        t = t.rstrip('/').replace('_', ' ')
        if t not in out:
            out.append(t)
    return out


ROM = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}


def natkey(t):
    """Sort key that orders 'Глава IX' after 'Глава VIII' and '10' after '9'."""
    out = []
    for part in re.split(r'(\d+|\b[IVXLC]+\b)', t):
        if part.isdigit():
            out.append((1, int(part)))
        elif part and re.fullmatch(r'[IVXLC]+', part):
            n = 0
            for a, b in zip(part, part[1:] + ' '):
                n += -ROM[a] if b != ' ' and ROM.get(b, 0) > ROM[a] else ROM[a]
            out.append((1, n))
        elif part:
            out.append((0, part))
    return out


def clean(t):
    t = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', ' ', t, flags=re.S)
    t = re.sub(r'\[\[(Категория|Category|[a-z\-]{2,12}):[^\]]*\]\]', ' ', t)
    lines = [l for l in t.splitlines() if not re.match(r'\s*(\||\{\{|\}\}|\*)', l)]
    return '\n'.join(lines)


def ordered(root, pages, texts):
    """Depth-first order: a page, then its children in link order, then unlinked children."""
    seen, out = set(), []

    def visit(p):
        if p in seen:
            return
        seen.add(p)
        out.append(p)
        kids = [q for q in pages if q.startswith(p + '/') and '/' not in q[len(p) + 1:]]
        linked = [q for q in links(texts.get(p, ''), p) if q in kids]
        for q in linked + sorted((q for q in kids if q not in linked), key=natkey):
            visit(q)

    visit(root)
    # orphans whose parent page does not exist
    for q in sorted((q for q in pages if q not in seen), key=natkey):
        visit(q)
    return out


os.makedirs(OUT, exist_ok=True)
for wid, author, name, title in json.load(open(CONF, encoding='utf-8')):
    path = f'{OUT}/{wid}.json'
    if os.path.exists(path):
        print('have', wid)
        continue
    root = resolve(title)
    if not root:
        print('MISSING', wid, title)
        continue
    subs = [s for s in subpages(root) if not SKIP.search(s[len(root):])]
    texts = contents([root] + subs)
    order = ordered(root, [s for s in subs if s in texts], texts)
    out = [[p[len(root):].lstrip('/') or '', clean(texts[p])] for p in order if p in texts]
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{wid}: {len(out)} pages', ' | '.join(t for t, _ in out[:8]))

"""Download the texts listed in lit_works.json from ru.wikisource.org.

Run with:  python -I fetch_lit.py lit_works.json raw/lit
For each work it fetches the main page and every subpage (chapters, editions)
and writes their wikitext, lightly cleaned, to raw/lit/<id>.txt.
Only the set of words matters later, so duplicate editions do no harm.
Works missing on Wikisource are reported and skipped.
Add your own texts as raw/lit/custom/<Author> - <Title>.txt (UTF-8).
"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8")

CONF, OUT = sys.argv[1], sys.argv[2]
API = 'https://ru.wikisource.org/w/api.php'
UA = {'User-Agent': 'rus-trainer-script/0.1 (personal study tool)'}
SKIP_SUB = re.compile(r'(Примечани|Комментари|Список редакций|/ДО\b|ДО$|Варианты)', re.I)


def api(**p):
    p.update(format='json', formatversion=2, maxlag=5)
    data = urllib.parse.urlencode(p).encode()
    for attempt in range(8):
        time.sleep(1.5)  # be polite: Wikisource rate-limits bursts
        try:
            with urllib.request.urlopen(urllib.request.Request(API, data=data, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception as e:  # rate limit or network hiccup: back off and retry
            print('  retry', e)
            time.sleep(20 * (attempt + 1))
    raise RuntimeError('API failed')


def resolve(title):
    r = api(action='query', titles=title, redirects=1)
    pg = r['query']['pages'][0]
    if not pg.get('missing'):
        return pg['title']
    # fall back to a search restricted to pages named "... (Author)"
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
    texts = []
    for i in range(0, len(titles), 20):
        r = api(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(titles[i:i + 20]))
        for pg in r['query']['pages']:
            if 'revisions' in pg:
                texts.append(pg['revisions'][0]['slots']['main']['content'])
        time.sleep(0.5)
    return texts


def clean(t):
    t = re.sub(r'<ref[^>]*/>|<ref[^>]*>.*?</ref>', ' ', t, flags=re.S)
    t = re.sub(r'\[\[(Категория|Category|[a-z\-]{2,12}):[^\]]*\]\]', ' ', t)
    lines = [l for l in t.splitlines() if not re.match(r'\s*(\||\{\{|\}\}|\*)', l)]
    return '\n'.join(lines)


os.makedirs(OUT, exist_ok=True)
works = json.load(open(CONF, encoding='utf-8'))
for wid, author, name, title in works:
    path = f'{OUT}/{wid}.txt'
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        print('have', wid)
        continue
    root = resolve(title)
    if not root:
        print('MISSING', wid, title)
        continue
    subs = [s for s in subpages(root) if not SKIP_SUB.search(s)]
    texts = contents([root] + subs)
    text = clean('\n'.join(texts))
    open(path, 'w', encoding='utf-8').write(text)
    print(f'{wid}: {root} pages={1 + len(subs)} chars={len(text)}')

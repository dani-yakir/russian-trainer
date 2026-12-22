"""Aspect of the verbs whose aspect is blank in data.js, from ru.wiktionary.org.

Run with:  python -I tools/fetch_aspect.py data.js raw/wikt/aspect.json
Each '{{гл ru INDEX ...}}' template gives one reading of the page: '|2в=1' marks a
biaspectual verb (двувидовой, 'b'), an index ending in 'СВ' a perfective one ('p'),
anything else an imperfective one ('i'). A page with an imperfective and a perfective
reading but no biaspectual one (сходить: спускаться / сходить в магазин) is 'h'.
Existing entries in the output are kept.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8")
API = 'https://ru.wiktionary.org/w/api.php'
UA = {'User-Agent': 'rus-trainer-script/0.2 (personal study tool)'}


def api(**p):
    p.update(format='json', formatversion=2, maxlag=5)
    data = urllib.parse.urlencode(p).encode()
    for attempt in range(8):
        time.sleep(1.0)
        try:
            with urllib.request.urlopen(urllib.request.Request(API, data=data, headers=UA), timeout=90) as r:
                return json.load(r)
        except Exception as e:
            print('  retry', e)
            time.sleep(15 * (attempt + 1))
    raise RuntimeError('API failed')


def russian_section(t):
    m = re.search(r'^=\s*\{\{-ru-\}\}\s*=\s*$', t, re.M)
    if not m:
        return ''
    rest = t[m.end():]
    n = re.search(r'^=\s*\{\{-[a-z\-]+-\}\}\s*=\s*$', rest, re.M)
    return rest[:n.start()] if n else rest



DATA, OUT = sys.argv[1], sys.argv[2]
s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
want = [r[0].replace("'", "") for r in D['v'] if r[2] == '']
have = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
todo = [w for w in want if w not in have]
print(len(want), 'blank;', len(todo), 'to fetch')


def aspects(t):
    out = set()
    for m in re.finditer(r'\{\{\s*гл ru\s+([^|}\n]*)((?:[^{}]|\{\{[^{}]*\}\})*)\}\}', t):
        idx, body = m.group(1).strip(), m.group(2)
        out.add('b' if re.search(r'\|\s*2в\s*=\s*1', body) else 'p' if re.search(r'СВ\b|СВ$', idx) or idx.endswith('СВ') else 'i')
    return out


for k in range(0, len(todo), 50):
    batch = todo[k:k + 50]
    r = api(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(batch))
    for pg in r['query']['pages']:
        if 'revisions' not in pg:
            have[pg['title']] = ''
            continue
        a = aspects(russian_section(pg['revisions'][0]['slots']['main']['content']))
        have[pg['title']] = 'b' if 'b' in a else 'h' if a == {'i', 'p'} else (a.pop() if a else '')
    print(' ', k + len(batch))
    json.dump(have, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
from collections import Counter
print(Counter(have[w] for w in want))
print({c: [w for w in want if have[w] == c][:12] for c in 'iph'})

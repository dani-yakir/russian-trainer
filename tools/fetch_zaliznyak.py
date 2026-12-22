"""Zaliznyak declension indices of nouns, from ru.wiktionary.org.

Run with:  python -I tools/fetch_zaliznyak.py data.js 1000 raw/wikt/zaliznyak.json
      or:  python -I tools/fetch_zaliznyak.py data.js 1000 raw/wikt/zaliznyak_v.json v
(the last form takes verbs and their '{{гл ru 6c ...}}' templates: '6c', '1aСВ', '^b/b(9)' ...)
Takes the N most frequent nouns of data.js, reads their Russian Wiktionary pages (50 per request)
and keeps, for each, every Russian noun template's index: 'ж 3*a', 'м 1c(1)', 'с 8°c, ё', ...
plus the template's extra parameters (Р= partitive, М= second locative, gen-pl=...).
Existing entries in the output are kept, so it can be re-run to extend the list.
"""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8")

DATA, N, OUT = sys.argv[1], int(sys.argv[2]), sys.argv[3]
POS = sys.argv[4] if len(sys.argv) > 4 else 'n'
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


def verb_templates(t):
    """Every '{{гл ru INDEX' template's index ('6c', '1aСВ', '^b/b(9)'); parameters are not kept."""
    return [(m.group(1).strip(), {}) for m in re.finditer(r'\{\{\s*гл ru\s+([^|}\n]*)', t)]


def templates(t):
    """Every '{{сущ-ru|...}}' or '{{сущ ru g anim index ...}}' template: (index, {param: value})."""
    out = []
    for m in re.finditer(r'\{\{\s*сущ([ -])ru\b', t):
        depth, i = 0, m.start()
        while i < len(t):  # find the matching }}
            if t.startswith('{{', i):
                depth += 1; i += 2
            elif t.startswith('}}', i):
                depth -= 1; i += 2
                if depth == 0:
                    break
            else:
                i += 1
        body = t[m.end():i - 2]
        parts, d, cur = [], 0, ''
        for ch in body:
            d += ch == '{'; d -= ch == '}'
            if ch == '|' and d == 0:
                parts.append(cur); cur = ''
            else:
                cur += ch
        parts.append(cur)
        named = {k.strip(): v.strip() for k, _, v in (p.partition('=') for p in parts[1:] if '=' in p.split('{')[0])}
        pos = [p.strip() for p in parts[1:] if '=' not in p.split('{')[0]]
        if m.group(1) == '-':   # {{сущ-ru|слово|м 1a ...}}
            index = pos[1] if len(pos) > 1 else ''
        else:                   # {{сущ ru m ina 3*a ...}}
            index = parts[0].strip()
        out.append((index.strip(), named))
    return out


s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('{'):s.rindex('}') + 1])
nouns = sorted(D[POS], key=lambda r: r[5])[:N]
words = [r[0].replace("'", '') for r in nouns]
have = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
todo = [w for w in words if w not in have]
print(len(todo), 'to fetch')
for i in range(0, len(todo), 50):
    batch = todo[i:i + 50]
    r = api(action='query', prop='revisions', rvprop='content', rvslots='main', titles='|'.join(batch), redirects=1)
    norm = {x['to']: x['from'] for x in r['query'].get('normalized', []) + r['query'].get('redirects', [])}
    for pg in r['query']['pages']:
        w = norm.get(pg['title'], pg['title'])
        if 'revisions' not in pg:
            have[w] = []
            continue
        have[w] = [[ix, kv] for ix, kv in (verb_templates if POS == 'v' else templates)(russian_section(pg['revisions'][0]['slots']['main']['content']))]
    for w in batch:
        have.setdefault(w, [])
    print(i + len(batch), 'done')
json.dump(have, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('no template:', [w for w in words if not have.get(w)][:60])

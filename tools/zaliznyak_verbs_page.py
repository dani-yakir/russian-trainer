"""HTML page: the 1000 commonest verbs in Zaliznyak's conjugation table, variation inside slots,
the trainer's 40 verb patterns and the exception families.

Run with:  python -I tools/zaliznyak_verbs_page.py data.js raw/wikt/zaliznyak_v.json zaliznyak.html zaliznyak_verbs.html
(the noun page zaliznyak.html lends its style sheet)
"""
import collections, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conjpat
from declpat import plain
sys.stdout.reconfigure(encoding="utf-8")
DATA, ZV, NOUNPAGE, OUT = sys.argv[1:5]
s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('{'):s.rindex('}') + 1])
Z = json.load(open(ZV, encoding='utf-8'))
STYLE = re.search(r'<style>.*?</style>', open(NOUNPAGE, encoding='utf-8').read(), re.S).group(0)
esc = html.escape
acc = lambda w: esc(re.sub(r"(?<=[аеёиоуыэюя])'", '\u0301', w)) if sum(c in 'аеёиоуыэюя' for c in w.replace("'", '')) > 1 else esc(w.replace("'", ''))


def unpack(lem, x):
    m = re.match(r'^(\d+)', x)
    return lem[:int(m.group(1))] + x[len(m.group(1)):] if m else x


TYPES = [(1, 'делать, терять, уметь', '-ать, -ять, -еть; основа наст. на гласный: делаю'),
         (2, 'рисовать, воевать', '-овать, -евать → -ую: рисую'),
         (3, 'толкнуть, исчезнуть', '-нуть → -ну; 3° теряет -ну- в прош.: исчез'),
         (4, 'строить, говорить', '-ить → -ю, -ишь'),
         (5, 'видеть, лежать, стоять', '-еть, -ать, -ять → -ю, -ишь'),
         (6, 'писать, брать', '-ать, -ять; основа наст. на согласный: пишу; 6° беру'),
         (7, 'нести, вести, класть', '-ти, -сть, -зть; основа на з, с, д, т, б'),
         (8, 'мочь, беречь', '-чь; основа на г, к: могу, берегу'),
         (9, 'тереть, умереть', '-ереть → -ру: умру, умер'),
         (10, 'колоть, бороться', '-оть → -ю: колю, колешь'),
         (11, 'бить, пить', '-ить → -ью: бью, пьёшь'),
         (12, 'мыть, петь, дуть', '-ыть, -еть, -уть → -ою, -ую'),
         (13, 'давать, вставать', '-авать → -аю: даю, даёшь'),
         (14, 'начать, взять, понять', '-ать, -ять → -ну, -му: начну, возьму'),
         (15, 'стать, одеть', '-ать, -еть → -ану, -ену'),
         (16, 'жить, плыть', '-ть → -ву: живу'),
         (0, 'особые', 'быть, есть, дать, идти, ехать')]
PRES = [('a', 'наст. и пов.: всегда на основе'), ('b', 'наст. и пов.: всегда на окончании'),
        ('c', 'наст.: на окончании только я и пов.: люблю́, лю́бишь'), ("c'", 'как c, но мы, вы, они на окончании: хочу́, хо́чешь, хоти́м')]
PAST = [('a', 'прош.: на основе'), ('b', 'прош.: на окончании: нёс, несла́, несло́'),
        ('c', 'прош.: на окончании только ж. р.: жил, жила́, жи́ло'), ("c'", 'как c, но ср. р. и мн. ч. колеблются: бра́ло / брало́'),
        ("c''", 'у глаголов на -ся: ж. р., ср. р. и мн. ч. на окончании, м. р. колеблется: начался́ / на́чался')]
SHOW = lambda st: st.replace("''", '″').replace("'", '′')

V = sorted(D['v'], key=lambda r: r[5])
rows = []
for wr, r in enumerate(V[:1000], 1):
    cells = conjpat.cells_of(r[0], [[unpack(r[0], v) for v in c.split('|')] if c else [] for c in r[4]])
    z = conjpat.choose_index([ix for ix, kv in Z.get(plain(r[0]), [])], r[2])
    st = z['stress'] if z else ''
    if z and '/' not in st and st:
        st += '/a'  # a present scheme alone means the past is stem-stressed
    rows.append(dict(lemma=r[0], en=r[1], rank=r[5], wrank=wr, cells=cells, z=z, st=st,
                     pt=r[7] if len(r) > 7 else -1, xc=r[8] if len(r) > 8 else None, sig=conjpat.signature(cells)))
cols = sorted({x['st'] for x in rows if x['z'] and x['st']},
              key=lambda k: ([p for p, _ in PRES].index(k.split('/')[0]) if k.split('/')[0] in [p for p, _ in PRES] else 9,
                             [p for p, _ in PAST].index(k.split('/')[1]) if '/' in k and k.split('/')[1] in [p for p, _ in PAST] else 9, k))
odd = set()


def sub_key(z):
    return f"{z['type'] or 'особ.'}{'*' if z['star'] else ''}{'°' if z['deg'] else ''}{SHOW(z['stress'])}{'(' + z['marks'] + ')' if z['marks'] else ''}"


def word_list(xs, limit=8):
    xs = sorted(xs, key=lambda x: x['rank'])
    f = lambda x: f"<span class='w{' odd' if x['lemma'] in odd else ''}' title='№ {x['wrank']} · {esc(x['en'])}'>{acc(x['lemma'])}</span>"
    head = ', '.join(f(x) for x in xs[:limit])
    if len(xs) > limit:
        head += f" <details class='more'><summary>ещё {len(xs) - limit}</summary>{', '.join(f(x) for x in xs[limit:])}</details>"
    return head


def variation():
    """Slots whose verbs have different endings or stress (our signatures differ)."""
    out, n = [], 0
    slots = collections.defaultdict(list)
    for x in rows:
        if x['z'] and x['sig']:
            slots[sub_key(x['z'])].append(x)
    for k, xs in sorted(slots.items(), key=lambda kv: -len(kv[1])):
        groups = collections.defaultdict(list)
        for x in xs:
            groups[x['sig']].append(x)
        if len(groups) < 2:
            continue
        gs = sorted(groups.values(), key=lambda g: (-len(g), g[0]['rank']))
        base = gs[0][0]
        lines = [f"<li><b>основная группа · {len(gs[0])}</b>: {', '.join(acc(x['lemma']) for x in gs[0][:8])}</li>"]
        for g in gs[1:]:
            rep = g[0]
            a, b = rep['sig'].split('.'), base['sig'].split('.')
            diffs = [i for i in range(13) if a[i] != '-' and b[i] != '-' and a[i] != b[i]]
            if not diffs:
                continue
            odd.update(x['lemma'] for x in g)
            show = '; '.join(f"{conjpat.CELLS[i]} <b>{acc(rep['cells'][i][0])}</b> <span class='vs'>(ср. {acc(base['cells'][i][0])})</span>"
                             for i in diffs[:4])
            lines.append(f"<li><b>{', '.join(acc(x['lemma']) for x in g[:6])}</b>: {show}</li>")
        if len(lines) > 1:
            n += 1
            out.append(f"<div class='var'><h4><span class='code'>{esc(k)}</span> · {len(xs)}</h4><ul>{''.join(lines)}</ul></div>")
    return ''.join(out), n


VAR, VARN = variation()


def grid():
    out = ["<table class='zt'><thead><tr><th>тип \\ ударение</th>" +
           ''.join(f"<th>{SHOW(c)}</th>" for c in cols) + '</tr></thead><tbody>']
    for t, ex, desc in TYPES:
        out.append(f"<tr><th><b>{t or 'особ.'}</b><span class='td'>{esc(ex)}</span><span class='td'>{esc(desc)}</span></th>")
        for c in cols:
            xs = [x for x in rows if x['z'] and x['z']['type'] == t and x['st'] == c]
            if not xs:
                out.append("<td class='empty'>·</td>")
                continue
            by = collections.defaultdict(list)
            for x in xs:
                by[sub_key(x['z'])].append(x)
            parts = [f"<div class='sk'><span class='code'>{esc(k)}</span> <span class='n'>{len(by[k])}</span><div>{word_list(by[k])}</div></div>"
                     for k in sorted(by, key=lambda k: -len(by[k]))]
            out.append(f"<td class='full'>{''.join(parts)}</td>")
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


def patterns():
    cum, out = 0, []
    for i, (lab, mi, n) in enumerate(D['vpat']):
        m = (D['n'] + D['v'])[mi]
        f = [unpack(m[0], c.split('|')[0]) if c else '—' for c in m[4]]
        cum += n
        ex = [x['lemma'] for x in rows if x['pt'] == i and x['lemma'] != m[0]][:7]
        out.append(f"<tr><td class='num'>{i + 1}</td><td class='code'>{esc(lab)}</td><td><b>{acc(m[0])}</b></td>"
                   f"<td>{acc(f[0])}, {acc(f[1])}, {acc(f[7])}</td><td class='num'>{n}</td><td class='num'>{cum / 10:.1f}%</td>"
                   f"<td class='ex'>{', '.join(acc(w) for w in ex)}</td></tr>")
    return ("<table class='pats'><thead><tr><th>№</th><th>Зализняк</th><th>образец</th><th>я, ты, она (прош.)</th>"
            "<th>слов</th><th>накоп.</th><th>ещё</th></tr></thead><tbody>" + ''.join(out) + '</tbody></table>')


def families():
    out = []
    for i, (t, n) in enumerate(D['vxf']):
        xs = [x for x in rows if x['xc'] and x['xc'][0] == i]
        if xs:
            out.append(f"<div><b>{esc(t)}</b> · {len(xs)} <span class='ex'>— {esc(n)}</span><br>{word_list(xs, 40)}</div>")
    return ''.join(out)


GRID = grid()
n_idx = sum(1 for x in rows if x['z'])
n_slots = len({sub_key(x['z']) for x in rows if x['z']})
legend_t = ''.join(f"<tr><td class='code'>{t or 'особ.'}</td><td>{esc(ex)}</td><td class='ex'>{esc(d)}</td></tr>" for t, ex, d in TYPES)
legend_s = ''.join(f"<tr><td class='code'>{SHOW(k)}</td><td>{esc(d)}</td></tr>" for k, d in PRES) + \
    ''.join(f"<tr><td class='code'>/{SHOW(k)}</td><td>{esc(d)}</td></tr>" for k, d in PAST)
cov = sum(p[2] for p in D['vpat'])
page = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Спряжение по Зализняку: 1000 частых глаголов</title>
<meta name="claude:search" content="Zaliznyak conjugation table for the 1000 most frequent Russian verbs: every verb sorted into its type (1-16 or irregular) and stress scheme, the variation found inside slots, the 40 commonest conjugation patterns of the Russian form trainer, and the exception families.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Old+Standard+TT:ital,wght@0,400;0,700;1,400&family=Prata&display=swap" rel="stylesheet">
{STYLE.replace('min-width:980px', 'min-width:1100px')}
</head><body><main>
<h1>Спряжение глаголов по Зализняку</h1>
<p class="sub">1000 самых частых глаголов, разложенные по ячейкам «Грамматического словаря»</p>
<div class="stats"><div><b>{n_idx}</b>с индексом из Викисловаря</div><div><b>{n_slots}</b>занятых индексов</div><div><b>{VARN}</b>индексов с разными формами внутри</div><div><b>{len(D['vpat'])}</b>образцов в игре</div><div><b>{cov / 10:.1f}%</b>частых глаголов они покрывают</div></div>
<p>Глагольный индекс Зализняка: <b>тип</b> 1–16 (по инфинитиву и основе настоящего времени) или «особ.» для неправильных глаголов, пометы <span class="code">°</span> (чередование в основе: брать → беру) и <span class="code">*</span> (беглая гласная), и <b>схема ударения</b>: буква до черты — настоящее время и повелительное наклонение, после черты — прошедшее время (без черты прошедшее на основе). Чередование согласных на конце основы (писать → пишу, любить → люблю) предсказуемо по согласному и в индексе не отмечается. Индексы взяты из русского Викисловаря. Наведите на слово — увидите частотный номер и значение. <span class="w odd">Подчёркнутые</span> слова спрягаются не так, как остальные в своей ячейке. Глаголы на -ся спрягаются как без -ся и стоят в той же ячейке. <a href="https://claude.ai/artifact/8yfv1cn1rru1zeENEWXVDQ">Склонение существительных</a> — на отдельной странице.</p>
<div class="legend"><div><h3>Типы</h3><table>{legend_t}</table></div><div><h3>Схемы ударения</h3><table>{legend_s}</table></div></div>
<h2>Таблица</h2><div class='scroll'>{GRID}</div>
<h2>Без индекса в Викисловаре</h2><div class="lists"><div>{word_list([x for x in rows if not x['z']], 40)}</div></div>
<h2>Разные формы внутри одной ячейки</h2>
<p>Слова одной ячейки сгруппированы по их настоящим окончаниям и ударениям (чередования на конце основы не считаются). Часто это повелительное наклонение (верь / помни / стой) или приставка вы́-, которая забирает ударение.</p>
{VAR}
<h2>{len(D['vpat'])} образцов для игры</h2>
<p>Образец — набор окончаний и движение ударения в 13 формах: инфинитив, шесть форм настоящего (или простого будущего) времени, четыре прошедшего, две повелительного. Сортировка по числу глаголов среди 1000 частых; приставочные глаголы считаются отдельно (сделать, переделать).</p>
<div class="scroll">{patterns()}</div>
<h2>Исключения</h2>
<p>Частые глаголы, которые не входят ни в один из образцов, по семьям.</p>
<div class="lists">{families()}</div>
<footer>Индексы: русский Викисловарь (CC BY-SA). Формы: OpenRussian.org (CC BY-SA). Частотность: НКРЯ и субтитры. Классификация: А. А. Зализняк, «Грамматический словарь русского языка».</footer>
</main></body></html>"""
open(OUT, 'w', encoding='utf-8').write(page)
print(OUT, len(page) // 1024, 'KB; columns', cols, '; slots with variation', VARN)

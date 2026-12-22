"""HTML page: the 1000 commonest nouns in Zaliznyak's declension table, variation inside slots,
and the trainer's 47 patterns.

Run with:  python -I tools/zaliznyak_page.py data.js raw/wikt/zal_analysis.json zaliznyak.html
(zal_analysis.json comes from tools/zaliznyak_table.py)
"""
import collections, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import declpat
sys.stdout.reconfigure(encoding="utf-8")
DATA, AN, OUT = sys.argv[1:4]
s = open(DATA, encoding='utf-8').read()
D = json.loads(s[s.index('{'):s.rindex('}') + 1])
A = json.load(open(AN, encoding='utf-8'))
rows = A['rows']
esc = html.escape
acc = lambda w: esc(re.sub(r"(?<=[аеёиоуыэюя])'", '\u0301', w)) if sum(c in 'аеёиоуыэюя' for c in w.replace("'", '')) > 1 else esc(w.replace("'", ''))
CASE = ['им.', 'род.', 'дат.', 'вин.', 'тв.', 'пр.']
CELL = [f'{c} ед.' for c in CASE] + [f'{c} мн.' for c in CASE]

TYPES = [(1, 'твёрдый согласный', 'стол, лампа, слово'), (2, 'мягкий согласный', 'день, неделя, поле'),
         (3, 'г, к, х', 'язык, книга, облако'), (4, 'ж, ш, ч, щ', 'нож, туча, жилище'),
         (5, 'ц', 'отец, улица, сердце'), (6, 'гласная или й (кроме и)', 'край, шея, счастье'),
         (7, 'и', 'гений, история, здание'), (8, '«третье склонение» и особые', 'часть, ночь, время')]
STRESS = [('a', 'всегда на основе'), ('b', 'всегда на окончании'), ('c', 'ед. на основе, мн. на окончании'),
          ('d', 'ед. на окончании, мн. на основе'), ('e', 'как c, но им. мн. на основе'),
          ('f', 'на окончании, кроме им. мн.'), ("b'", 'b, но тв. ед. на основе'), ("d'", 'd, но вин. ед. на основе'),
          ("f'", 'f, но вин. ед. на основе'), ("f''", 'f, но тв. ед. на основе')]
SHOW = lambda st: st.replace("''", '″').replace("'", '′')
GEN = [('m', 'Мужской род'), ('f', 'Женский род'), ('n', 'Средний род')]

idx_words = collections.defaultdict(list)
for x in rows:
    if x['z'] and x['z']['type'] not in ('adj', 0):
        idx_words[x['idx']].append(x)
var = A['variation']
odd = set()  # filled by variation()


def sub_key(z):
    return f"{z['type']}{'*' if z['star'] else ''}{'°' if z['deg'] else ''}{SHOW(z['stress'])}{z['circ']}"


def word_list(xs, limit=10):
    xs = sorted(xs, key=lambda x: x['rank'])
    f = lambda x: f"<span class='w{' odd' if x['lemma'] in odd else ''}' title='№ {x['wrank']} · {esc(x['en'])}'>{acc(x['lemma'])}</span>"
    head = ', '.join(f(x) for x in xs[:limit])
    if len(xs) > limit:
        head += f" <details class='more'><summary>ещё {len(xs) - limit}</summary>{', '.join(f(x) for x in xs[limit:])}</details>"
    return head


def grid(g):
    cols = [st for st, _ in STRESS]
    used = [r for r in rows if r['z'] and r['z']['gender'] == g and isinstance(r['z']['type'], int) and r['z']['type'] > 0]
    out = [f"<table class='zt'><thead><tr><th>тип \\ ударение</th>" + ''.join(f"<th title='{esc(d)}'>{SHOW(st)}</th>" for st, d in STRESS) + '</tr></thead><tbody>']
    for t, desc, ex in TYPES:
        out.append(f"<tr><th><b>{t}</b><span class='td'>{esc(desc)}</span></th>")
        for st in cols:
            xs = [r for r in used if r['z']['type'] == t and r['z']['stress'] == st]
            if not xs:
                out.append("<td class='empty'>·</td>")
                continue
            by = collections.defaultdict(list)
            for r in xs:
                by[sub_key(r['z'])].append(r)
            parts = []
            for k in sorted(by, key=lambda k: -len(by[k])):
                parts.append(f"<div class='sk'><span class='code'>{esc(k)}</span> <span class='n'>{len(by[k])}</span><div>{word_list(by[k], 8)}</div></div>")
            out.append(f"<td class='full' data-n='{len(xs)}'>{''.join(parts)}</td>")
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


# the endings each case can have (sg nom … prep, pl nom … prep); anything else is a zero ending
CASE_END = ['а я о е ё и', 'а я и ы у ю', 'у ю е и', 'а я у ю о е ё', 'ом ем ём ой ей ёй ою ею ью ью', 'е и у ю ё',
            'и ы а я е', 'ов ев ёв ей', 'ам ям', 'и ы а я ов ев ей', 'ами ями ьми ми', 'ах ях']


def tail(x):
    """Each cell's grammatical ending (zero if none) and whether the stress is on it.
    Stem changes (у́гол / угла́, лёд / льда, пе́сен / вечери́нок) are spelling, not a different pattern."""
    out = []
    for i, f in enumerate(x['forms']):
        p = f.replace("'", '')
        if not p:
            out.append(None); continue
        e = next((e for e in sorted(CASE_END[i % 6 + (6 if i >= 6 else 0)].split(), key=len, reverse=True)
                  if p.endswith(e) and len(p) > len(e)), '')
        if i == 0 and x['g'] == 'm':
            e = ''
        si = declpat.stress_at(f)
        st = bool(e) and si >= len(p) - len(e)
        prev = p[-len(e) - 1] if e else ''
        e = e.replace('ы', 'и')
        if e:  # hard/soft spelling within one slot: ноча́м / частя́м, бу́дущем / про́шлом
            e = {'я': 'а', 'ю': 'у'}.get(e[0], e[0]) + e[1:]
            if prev in 'жшчщц' and not st and e[:1] == 'е':
                e = 'о' + e[1:]
        out.append((e, st))
    return out


def real_diffs(rep, base):
    a, b = tail(rep), tail(base)
    return [i for i in range(12) if i not in (3, 9) and a[i] and b[i] and a[i] != b[i]]


def variation():
    out = []
    for k, gs in sorted(var.items(), key=lambda kv: -sum(g['n'] for g in kv[1])):
        base = next(x for x in rows if x['lemma'] == gs[0]['words'][0])
        lines = [f"<li><b>основная группа · {gs[0]['n']}</b>: {', '.join(acc(w) for w in gs[0]['words'][:8])}</li>"]
        shown = 0
        for g in gs[1:]:
            rep = next(x for x in rows if x['lemma'] == g['words'][0])
            diffs = real_diffs(rep, base)
            if not diffs:
                continue
            shown += 1
            odd.update(g['words'])
            show = '; '.join(f"{CELL[i]} <b>{acc(rep['forms'][i])}</b> <span class='vs'>(ср. {acc(base['forms'][i])})</span>"
                             for i in diffs[:4] if rep['forms'][i] and base['forms'][i])
            ex = ', '.join(acc(w) for w in g['words'][:6])
            extra = f" <span class='code'>{' '.join(g['extra'])}</span>" if g['extra'] else ''
            lines.append(f"<li><b>{ex}</b>{extra}: {show}</li>")
        if not shown:
            continue
        out.append(f"<div class='var'><h4><span class='code'>{esc(k)}</span> · {sum(g['n'] for g in gs)}</h4><ul>{''.join(lines)}</ul></div>")
    return ''.join(out)


def patterns():
    W = [r for r in D['n']]
    unpack = lambda lem, x: (lem[:int(re.match(r'^\d+', x).group())] + x[len(re.match(r'^\d+', x).group()):]) if re.match(r'^\d+', x) else x
    top = sorted(D['n'], key=lambda r: r[5])[:1000]
    cum, out = 0, []
    for i, (lab, mi, n) in enumerate(D['pat']):
        m = W[mi]
        f = [unpack(m[0], c.split('|')[0]) if c else '—' for c in m[4]]
        cum += n
        ex = [r[0] for r in top if len(r) > 7 and r[7] == i and r[0] != m[0]][:7]
        out.append(f"<tr><td class='num'>{i + 1}</td><td class='code'>{esc(lab)}</td><td><b>{acc(m[0])}</b></td>"
                   f"<td>{acc(f[1])}, {acc(f[6])}, {acc(f[7])}</td><td class='num'>{n}</td><td class='num'>{cum / 10:.1f}%</td>"
                   f"<td class='ex'>{', '.join(acc(w) for w in ex)}</td></tr>")
    return ("<table class='pats'><thead><tr><th>№</th><th>Зализняк</th><th>образец</th><th>род. ед., им. мн., род. мн.</th>"
            "<th>слов</th><th>накоп.</th><th>ещё</th></tr></thead><tbody>" + ''.join(out) + '</tbody></table>')


others = {
    'Склоняются как прилагательные': [x for x in rows if x['z'] and x['z']['type'] == 'adj'],
    'Несклоняемые (тип 0)': [x for x in rows if x['z'] and x['z']['type'] == 0],
    'Общий род (мо-жо)': [x for x in rows if x['z'] and x['z']['gender'] == 'mf'],
    'Без индекса в Викисловаре': [x for x in rows if not x['z']],
}
st = A['stats']
n_slots = len({x['idx'] for x in rows if x['z']})
legend_t = ''.join(f"<tr><td class='code'>{t}</td><td>{esc(d)}</td><td class='ex'>{esc(e)}</td></tr>" for t, d, e in TYPES)
legend_s = ''.join(f"<tr><td class='code'>{SHOW(k)}</td><td>{esc(d)}</td></tr>" for k, d in STRESS)
VAR = variation()
VARN = VAR.count("class='var'")
GRIDS = ''.join(f"<h2>{t}</h2><div class='scroll'>{grid(g)}</div>" for g, t in GEN)
page = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Склонение по Зализняку: 1000 частых существительных</title>
<meta name="claude:search" content="Zaliznyak declension table for the 1000 most frequent Russian nouns: every noun sorted into its gender, stem type and stress scheme slot, the variation found inside slots, and the 47 commonest declension patterns used by the Russian form trainer.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Old+Standard+TT:ital,wght@0,400;0,700;1,400&family=Prata&display=swap" rel="stylesheet">
<style>
:root{{color-scheme:light dark;--paper:light-dark(#f3ead6,#1b1712);--card:light-dark(#f8f1e1,#231e17);--ink:light-dark(#2b2118,#e9dfc8);--muted:light-dark(#6b5c48,#a89878);--line:light-dark(#d6c7a6,#4a3f30);--red:light-dark(#962a22,#e0796c);--gold:#c8a456;--hl:light-dark(#efe1bd,#3a3122)}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 "Old Standard TT",Georgia,serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 18px 60px}}h1,h2,h3{{font-family:Prata,serif;font-weight:400}}h1{{font-size:30px;margin:0 0 6px;text-align:center}}
h2{{font-size:23px;margin:42px 0 10px;border-bottom:1px solid var(--line);padding-bottom:6px}}h3{{font-size:19px;margin:26px 0 8px}}
.sub{{text-align:center;color:var(--muted);font-style:italic;margin:0 0 22px}}p{{max-width:72ch}}
.stats{{display:flex;flex-wrap:wrap;gap:10px;margin:16px 0}}.stats div{{background:var(--card);border:1px solid var(--line);padding:8px 14px}}.stats b{{font-size:24px;display:block}}
.code{{font-family:"Old Standard TT",serif;font-weight:700;color:var(--red);white-space:nowrap}}.n{{color:var(--muted);font-size:14px}}
.scroll{{overflow-x:auto}}table{{border-collapse:collapse}}
.zt{{width:100%;min-width:980px;font-size:15px;table-layout:fixed}}.zt th,.zt td{{border:1px solid var(--line);padding:5px 6px;vertical-align:top;text-align:left}}
.zt thead th{{font-family:Prata,serif;text-align:center;background:var(--card)}}.zt tbody th{{width:118px;background:var(--card);font-weight:400}}.zt tbody th b{{font-size:19px;margin-right:6px}}
.td{{display:block;font-size:12.5px;color:var(--muted);line-height:1.25}}.zt td.empty{{color:var(--line);text-align:center;vertical-align:middle}}.zt td.full{{background:var(--card)}}
.sk+.sk{{margin-top:6px;padding-top:6px;border-top:1px dotted var(--line)}}.w.odd{{text-decoration:underline dotted var(--red);text-underline-offset:3px}}
details.more{{display:inline}}details.more summary{{display:inline;cursor:pointer;color:var(--muted);font-style:italic}}
.legend{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:18px}}.legend table td{{padding:3px 8px;border-bottom:1px solid var(--line);vertical-align:top}}.ex{{color:var(--muted);font-style:italic}}
.var{{background:var(--card);border:1px solid var(--line);padding:4px 16px;margin:10px 0}}.var h4{{margin:8px 0 4px;font-weight:400}}.var ul{{margin:4px 0 10px;padding-left:20px}}.vs{{color:var(--muted)}}
.pats{{width:100%;font-size:15.5px}}.pats th,.pats td{{border-bottom:1px solid var(--line);padding:5px 8px;text-align:left;vertical-align:top}}.pats th{{font-family:Prata,serif;font-weight:400;background:var(--card)}}.num{{text-align:right;font-variant-numeric:tabular-nums}}
.lists div{{margin:8px 0}}footer{{color:var(--muted);font-size:14px;margin-top:40px;border-top:1px solid var(--line);padding-top:10px}}
a{{color:var(--red)}}
</style></head><body><main>
<h1>Склонение существительных по Зализняку</h1>
<p class="sub">1000 самых частых существительных, разложенные по ячейкам «Грамматического словаря»</p>
<div class="stats"><div><b>{st['agree'] + st['mismatch'] + st['no forms']}</b>с индексом из Викисловаря</div><div><b>{n_slots}</b>занятых индексов</div><div><b>{VARN}</b>индексов с разными формами внутри</div><div><b>{len(D['pat'])}</b>образцов в игре</div><div><b>{sum(p[2] for p in D['pat']) / 10:.1f}%</b>частых слов они покрывают</div></div>
<p>Индекс Зализняка — это код, по которому из словарной формы строятся все формы слова: <b>род</b> (м, ж, с), <b>тип основы</b> 1–8 (по последней букве основы), <b>схема ударения</b> a–f, и пометы: <span class="code">*</span> беглая гласная (сон → сна, точка → точек), <span class="code">°</span> особое чередование основы (время → времена), <span class="code">①</span> <span class="code">②</span> необычные им. и род. мн. (дом → дома́, глаз → глаз). Индексы взяты из русского Викисловаря; при омонимах выбран тот, чья схема ударения совпадает с формами слова. Наведите на слово — увидите частотный номер и значение. <span class="w odd">Подчёркнутые</span> слова склоняются не так, как остальные в своей ячейке (см. ниже).</p>
<div class="legend"><div><h3>Типы основы</h3><table>{legend_t}</table></div><div><h3>Схемы ударения</h3><table>{legend_s}</table></div></div>
{GRIDS}
<h2>Прочие</h2><div class="lists">{''.join(f"<div><b>{k}</b> · {len(v)}: {word_list(v, 40)}</div>" for k, v in others.items() if v)}</div>
<h2>Разные формы внутри одной ячейки</h2>
<p>Индекс описывает правильное склонение; неправильности Зализняк выносит в отдельные пометы статьи (брат — бра́тья, де́рево — дере́вья). Здесь слова одной ячейки сгруппированы по их настоящим окончаниям и ударениям. <span class="code">П₂</span> — второй предложный (в лесу́), <span class="code">Р₂</span> — второй родительный (ча́ю).</p>
{VAR}
<h2>47 образцов для игры</h2>
<p>Образец — это набор окончаний и движение ударения во всех 12 формах; правописание (книги / лампы) и одушевлённость (вин. = им. или род.) не различаются. Образцы отсортированы по числу слов среди 1000 частых. Двойной индекс (<span class="code">м 3b/1b</span>) значит, что слова разных типов основы склоняются одинаково.</p>
<div class="scroll">{patterns()}</div>
<p><a href="https://claude.ai/artifact/HDWyRRvo1eUmtYMfECEFh6">Спряжение глаголов по Зализняку</a> — та же таблица для 1000 частых глаголов.</p>
<footer>Индексы: русский Викисловарь (CC BY-SA). Формы: OpenRussian.org, исправленные по английскому Викисловарю (CC BY-SA). Частотность: НКРЯ и субтитры. Классификация: А. А. Зализняк, «Грамматический словарь русского языка».</footer>
</main></body></html>"""
open(OUT, 'w', encoding='utf-8').write(page)
print(OUT, len(page) // 1024, 'KB')

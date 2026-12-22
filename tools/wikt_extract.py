"""Extract what the trainer needs from the kaikki.org English-Wiktionary dump for Russian.

Run with:  python -I tools/wikt_extract.py raw/wikt/kaikki-ru.jsonl raw raw/wikt/ru_compact.json

Keeps only words that OpenRussian also has (the trainer's dictionary). For every word and part of
speech it keeps one block per etymology (same-sounding words such as ток 'current' and ток
'threshing floor' are separate blocks), each with
  en:    the English senses, with short usage labels such as (colloq.)
  forms: the inflected forms with their grammatical tags, stress marked with U+0301
Source: Wiktionary (CC BY-SA 4.0), via kaikki.org.
"""
import csv, json, re, sys

SRC, RAW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
CYR = re.compile(r"^[а-яё-]+$")

known = set()
for name in ('nouns', 'verbs', 'adjectives', 'others'):
    with open(f"{RAW}/{name}.csv", encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if r['bare']:
                known.add(r['bare'].replace('ё', 'е').lower())

POS = {'noun': 'n', 'verb': 'v', 'adj': 'a', 'det': 'a', 'adv': 'o', 'pron': 'o', 'prep': 'o', 'conj': 'o',
       'particle': 'o', 'intj': 'o', 'num': 'o', 'postp': 'o', 'predicative': 'o'}
LABEL = {'colloquial': 'colloq.', 'figuratively': 'fig.', 'obsolete': 'obs.', 'archaic': 'arch.', 'dated': 'dated',
         'slang': 'slang', 'vulgar': 'vulg.', 'dialectal': 'dial.', 'rare': 'rare', 'humorous': 'humor.',
         'derogatory': 'derog.', 'poetic': 'poet.', 'ironic': 'iron.', 'informal': 'inf.', 'literary': 'lit.',
         'formal': 'formal', 'pejorative': 'pejor.', 'offensive': 'offens.', 'endearing': 'endear.'}
SKIP_SENSE = {'form-of', 'alt-of', 'misspelling', 'pronunciation-spelling', 'abbreviation', 'Internet'}
SKIP_FORM = {'romanization', 'table-tags', 'inflection-template', 'class', 'canonical', 'alternative'}

out = {}
with open(SRC, encoding='utf-8') as f:
    for line in f:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        word, pos = d.get('word', ''), POS.get(d.get('pos'))
        if not pos or not CYR.match(word) or word.replace('ё', 'е') not in known:
            continue
        en = []
        for s in d.get('senses', []):
            tags = set(s.get('tags', []))
            if 'form_of' in s or 'alt_of' in s or tags & SKIP_SENSE or not s.get('glosses'):
                continue
            g = s['glosses'][-1].strip()
            labels = [LABEL[t] for t in s.get('tags', []) if t in LABEL]
            if labels:
                g = f"({', '.join(labels)}) {g}"
            if g and g not in en:
                en.append(g)
        forms = [[x['form'], x.get('tags', [])] for x in d.get('forms', [])
                 if x.get('form') and x['form'] != '-' and not set(x.get('tags', [])) & SKIP_FORM]
        if not en and not forms:
            continue
        out.setdefault(f"{word.replace('ё', 'е')}|{pos}", []).append({'en': en, 'forms': forms})

with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False)
print(len(out), 'word/part-of-speech entries')

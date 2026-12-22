"""Prepare «Приглашение на казнь» (АСТ/Corpus 2021 EPUB) for chapter review.

Usage: python -I tools/prep_invitation.py book.txt "raw/lit/custom/Набоков - Приглашение на казнь.txt"
where book.txt comes from tools/epub2txt.py.

This edition's EPUB lacks the headings of chapters IV, X and XX and spells III as "Ill".
The missing chapters are found by their first words (located by scene change; check them
against your paper copy and edit START below if one is off). Front matter, the editor's
preface and the endnotes are dropped.
"""
import re, sys

src, out = sys.argv[1], sys.argv[2]
lines = open(src, encoding='utf-8').read().splitlines()

START = {  # chapter -> first words of its first paragraph
    'IV': 'Она вошла, воспользовавшись утренним явлением Родиона',
    'X': '– Когда волчонок ближе познакомится с моими взглядами',
    'XX': 'Цинцинната повели по каменным переходам',
}

first = next(i for i, l in enumerate(lines) if l.strip() == 'I')      # chapter I heading
end = max(i for i, l in enumerate(lines) if l.strip() == 'Примечания')  # endnotes
body = []
for l in lines[first:end]:
    s = l.strip().replace('\xa0', ' ')
    if s == 'Ill':
        l = 'III'
    for ch, words in START.items():
        if s.startswith(words):
            body.append(ch)
    body.append(re.sub(r'\[\d+\]', '', l))  # footnote markers

heads = [l for l in body if re.fullmatch(r'[IVX]+', l.strip())]
assert len(heads) == 20, heads
open(out, 'w', encoding='utf-8').write('\n'.join(body) + '\n')
print('chapters:', ' '.join(heads))

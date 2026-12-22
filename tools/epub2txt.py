"""Convert an EPUB to plain text in reading order: one paragraph per line,
headings on their own lines.  Usage: python -I epub2txt.py book.epub out.txt"""
import html, re, sys, zipfile, posixpath
src, out = sys.argv[1], sys.argv[2]
z = zipfile.ZipFile(src)
opf = re.search(r'full-path="([^"]+)"', z.read('META-INF/container.xml').decode()).group(1)
o = z.read(opf).decode('utf-8')
items = dict(re.findall(r'<item[^>]*href="([^"]+)"[^>]*id="([^"]+)"', o))
items = {v: k for k, v in items.items()} | {i: h for h, i in re.findall(r'<item[^>]*id="([^"]+)"[^>]*href="([^"]+)"', o)}
spine = re.findall(r'<itemref[^>]*idref="([^"]+)"', o)
base = posixpath.dirname(opf)
parts = []
for idref in spine:
    t = z.read(posixpath.join(base, items[idref])).decode('utf-8')
    t = re.sub(r'(?s)<head.*?</head>', '', t)
    t = re.sub(r'(?i)<a[^>]*class="note[^"]*"[^>]*>.*?</a>', '', t)          # footnote markers
    t = re.sub(r'(?i)</?(p|div|h[1-6]|br|li|tr|section)[^>]*>', '\n', t)
    t = html.unescape(re.sub(r'<[^>]+>', '', t))
    parts.append(t)
text = re.sub(r'\n\s*\n+', '\n', '\n'.join(parts)).strip() + '\n'
open(out, 'w', encoding='utf-8').write(text)
print(len(text), 'chars')

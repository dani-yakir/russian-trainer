"""Inline data.js into index.html -> russian-trainer.html (one portable file)."""
import sys
d = sys.argv[1]
html = open(f"{d}/index.html", encoding="utf-8").read()
data = open(f"{d}/data.js", encoding="utf-8").read()
tag = '<script src="data.js"></script>'
assert tag in html
import os
sents = open(f"{d}/sents.js", encoding="utf-8").read() if os.path.exists(f"{d}/sents.js") else ""
# the sentence bank is a separate file in the web version (loaded when the game opens); here it is inlined
open(f"{d}/russian-trainer.html", "w", encoding="utf-8").write(html.replace(tag, "<script>" + data + "</script>" + ("<script>" + sents + "</script>" if sents else "")))
print("ok")

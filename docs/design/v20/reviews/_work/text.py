# -*- coding: utf-8 -*-
import io, os, re, glob, html, json

ROOT = r"D:/健脑/docs/design/v18/out"
OUT = r"D:/健脑/docs/design/v20/reviews/_work/text.txt"

def strip(h):
    h = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", h)
    h = re.sub(r"(?s)<!--.*?-->", " ", h)
    h = re.sub(r"(?i)</(p|div|li|tr|h[1-6]|section|article|figcaption|button|a|td|th)>", "\n", h)
    h = re.sub(r"(?i)<br\s*/?>", "\n", h)
    t = re.sub(r"(?s)<[^>]+>", " ", h)
    t = html.unescape(t)
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()

buf = []
for f in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
    base = os.path.basename(f)
    h = io.open(f, encoding="utf-8").read()
    buf.append("\n" + "=" * 70 + "\n## " + base + "\n" + strip(h) + "\n")
io.open(OUT, "w", encoding="utf-8").write("".join(buf))
print("OK text.txt")
import io, os, re, sys, base64
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
FLAT = os.path.join(ROOT, "flat")
os.makedirs(FLAT, exist_ok=True)

def to_uri(path, maxedge=1800, q=78):
    if not os.path.exists(path):
        return None
    im = Image.open(path).convert("RGB")
    w, h = im.size
    if max(w, h) > maxedge:
        k = maxedge / float(max(w, h))
        im = im.resize((int(w * k), int(h * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

cache = {}
def resolve(src):
    if src.startswith("data:"):
        return src
    p = os.path.normpath(os.path.join(ROOT, "src", "pages", src))
    if p in cache:
        return cache[p]
    u = to_uri(p)
    cache[p] = u
    return u

total = 0
miss = 0
for fn in sorted(os.listdir(OUT)):
    if not fn.endswith(".html"):
        continue
    html = io.open(os.path.join(OUT, fn), encoding="utf-8").read()
    def rep_url(m):
        global miss
        src = m.group(1).strip().strip('"').strip("'")
        if src.startswith("data:"):
            return m.group(0)
        u = resolve(src)
        if u is None:
            miss += 1
            return m.group(0)
        return 'url("%s")' % u
    html = re.sub(r'url\(\s*["\']?([^"\')]+)["\']?\s*\)', rep_url, html)
    def rep_img(m):
        global miss
        src = m.group(2).strip()
        if src.startswith("data:"):
            return m.group(0)
        u = resolve(src)
        if u is None:
            miss += 1
            return m.group(0)
        return m.group(1) + u + m.group(3)
    html = re.sub(r'(<img[^>]*?\ssrc=")([^"]+)(")', rep_img, html)
    dst = os.path.join(FLAT, fn)
    io.open(dst, "w", encoding="utf-8").write(html)
    n = os.path.getsize(dst)
    total += n
    print("%-16s %8d" % (fn, n))

print("total %d bytes, unresolved %d, cached %d" % (total, miss, len(cache)))

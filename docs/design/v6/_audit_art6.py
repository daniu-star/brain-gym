# -*- coding: utf-8 -*-
"""Pass 6 (final): recompute every art metric on the ACTUALLY SHIPPED set
art-sd/ui, and check the landing page's vertical extent."""
import os, re, glob, json
import numpy as np
from PIL import Image, ImageFilter

UI = "docs/design/v6/art-sd/ui"
def load(p):
    im = Image.open(p).convert("RGB"); return np.asarray(im, np.float32)/255.
def L(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]

BAND = {"night": (0.28, 0.40), "paper": (0.44, 0.58)}
def band_of(x):
    for k, (lo, hi) in BAND.items():
        if lo <= x <= hi: return k
    return "OUT"

def sym(a):
    g = L(a); f = g[:, ::-1]
    return float(1 - np.abs(g-f).mean()/max(1e-6, g.std()))

def centroid(a):
    g = L(a); w = np.clip(g-g.min(), 0, None)**2
    h, wd = w.shape
    ys, xs = np.mgrid[0:h, 0:wd]
    s = w.sum()
    return float((xs*w).sum()/s/wd), float((ys*w).sum()/s/h)

def hue(a):
    mx = a.max(2); mn = a.min(2); d = mx-mn
    h = np.zeros_like(mx); m = d > 1e-6
    r, g, b = a[...,0], a[...,1], a[...,2]
    i = m & (mx == r); h[i] = ((g-b)[i]/d[i]) % 6
    i = m & (mx == g); h[i] = ((b-r)[i]/d[i])+2
    i = m & (mx == b); h[i] = ((r-g)[i]/d[i])+4
    h *= 60
    s = np.where(mx > 1e-6, d/np.maximum(mx, 1e-6), 0)
    sel = s > 0.10
    if sel.sum() < 200: return None
    hh = h[sel]
    am = ((hh >= 15) & (hh <= 40)).mean(); te = ((hh >= 165) & (hh <= 185)).mean()
    return float(am), float(te), float(1-am-te), float(hh.mean()), float(hh.std())

def pools(a):
    g = L(a); h, w = g.shape
    im = Image.fromarray((g*255).astype(np.uint8)).resize((64, max(8, int(64*h/w))), Image.BOX)
    gs = np.asarray(im.filter(ImageFilter.GaussianBlur(2)), np.float32)/255.
    thr = np.quantile(gs, .975); m = gs >= thr
    seen = np.zeros_like(m, bool); blobs = []
    ys, xs = np.nonzero(m)
    H, W = m.shape
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]: continue
        st = [(y0, x0)]; seen[y0, x0] = True; pts = []
        while st:
            y, x = st.pop(); pts.append((y, x))
            for dy, dx in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                ny, nx = y+dy, x+dx
                if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; st.append((ny, nx))
        if len(pts) >= 2: blobs.append(pts)
    if not blobs: return 0, 0
    blobs.sort(key=len, reverse=True)
    info = []
    for pts in blobs[:5]:
        ys2 = [p[0] for p in pts]; xs2 = [p[1] for p in pts]
        info.append((np.mean(xs2)/W, np.mean(ys2)/H, max(gs[p] for p in pts)))
    main = info[0]
    far = [i for i in info[1:] if i[2] >= main[2]*0.60 and abs(i[0]-main[0])+abs(i[1]-main[1]) > 0.30]
    return len(info), len(far)

print(f"{'id':9}{'lum':>7}{'band':>9}{'cx':>7}{'cy':>6}{'sym':>7}{'amber':>7}{'teal':>6}{'3rd':>6}{'H':>7}{'pools':>6}{'far':>4}")
rows = []
for p in sorted(glob.glob(os.path.join(UI, "ART-*.jpg"))):
    a = load(p); g = L(a)
    lum = float(g.mean()); cx, cy = centroid(a); h = hue(a); npool, far = pools(a)
    k = os.path.basename(p)[:-4]
    rows.append((k, lum, cx, cy, sym(a), h, npool, far))
    print(f"{k:9}{lum:7.3f}{band_of(lum):>9}{cx:7.3f}{cy:6.3f}{sym(a):7.3f}"
          f"{h[0]:7.2f}{h[1]:6.2f}{h[2]:6.2f}{h[3]:7.1f}{npool:6d}{far:4d}")

print("\n--- summary ---")
lum = np.array([r[1] for r in rows]); cx = np.array([r[2] for r in rows])
print(f"lum {lum.min():.3f}-{lum.max():.3f} (跨度 {lum.max()/lum.min():.1f}x), sd {lum.std():.3f}")
print(f"越界(不在 .28-.40/.44-.58 两档): {[r[0] for r in rows if band_of(r[1])=='OUT']}")
print(f"重心落 48-52% 中线: {[r[0] for r in rows if 0.48 <= r[2] <= 0.52]}")
print(f"对称度>0.5 (镜像感): {[(r[0], round(r[4],2)) for r in rows if r[4] > 0.5]}")
print(f"第三色相>6%: {sum(1 for r in rows if r[5][2] > 0.06)}/16   >25%: {[r[0] for r in rows if r[5][2] > 0.25]}")
print(f"teal 缺失(<.05): {[r[0] for r in rows if r[5][1] < 0.05]}")
print(f"有第二亮源(远/≥60%主亮): {[(r[0], r[7]) for r in rows if r[7] >= 1]}")
print(f"颗粒: 见 pass3 (grade lag1 -0.132±0.048)")

print("\n--- landing: where does the text live on a 2716-tall page? ---")
src = open("docs/design/html-v6/01-landing.html", encoding="utf-8").read()
tops = [int(t) for t in re.findall(r"top:(\d+)px", src)]
print(f"text boxes: n={len(tops)}  top min {min(tops)} max {max(tops)}")
import collections
buck = collections.Counter(min(t//200, 13) for t in tops)
for b in sorted(buck): print(f"  y {b*200:5d}-{b*200+199:5d}: {'#'*buck[b]} ({buck[b]})")

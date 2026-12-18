# -*- coding: utf-8 -*-
"""Pass 5: the two full-page JPEG plates (01-landing 1440x2716, 08-mobile 390x844)
— what are they, are the numbers on them readable, and are they even photos?"""
import re, base64, io, os
import numpy as np
from PIL import Image

def getplate(f):
    src = open(f, encoding="utf-8").read()
    m = re.search(r'data:image/(jpeg|jpg|png|webp);base64,([A-Za-z0-9+/=\s]{200,})', src)
    b = base64.b64decode(re.sub(r"\s", "", m.group(2)))
    return Image.open(io.BytesIO(b)).convert("RGB"), src

def L(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]

def report(path):
    im, src = getplate(path)
    a = np.asarray(im, np.float32)/255.
    g = L(a)
    h, w = g.shape
    print(f"\n===== {os.path.basename(path)}  plate {w}x{h}  (page CSS height?)")
    m = re.search(r'width:\s*(\d+)px;\s*height:\s*(\d+)px', src)
    print("   page box:", m.groups() if m else "n/a")
    print(f"   lum mean {g.mean():.3f} std {g.std():.3f} p05 {np.quantile(g,.05):.3f} p95 {np.quantile(g,.95):.3f}")
    # flat-area fraction (paper?) and palette hits
    for name, rgb in (("warm paper #F6F2E9", (246,242,233)), ("cinnabar #B0491D", (176,73,29)), ("lime #D6F25F", (214,242,95))):
        d = np.abs(a*255 - np.array(rgb)).max(2)
        print(f"   {name:22} pixels within 12/255: {(d<12).mean()*100:6.2f}%")
    # is it a flat texture or a detailed photo/screenshot?
    gx = np.abs(np.diff(g, axis=1)); ga = gx.mean()
    print(f"   |dx| mean {ga:.4f}   edge>0.10 frac {(gx>0.10).mean()*100:.1f}%  (photo ~.02-.05)")
    # text rows: rows with many mid-contrast high-freq runs -> baked-in text?
    rows = (gx > 0.08).mean(1)
    print(f"   rows with >8% high-freq pixels: {(rows>0.08).sum()} / {h}")
    # 12 horizontal bands
    print("   band  lum   std  edge%")
    n = 12
    for i in range(n):
        s = slice(i*h//n, (i+1)*h//n)
        print(f"   {i:2d}   {g[s].mean():.3f} {g[s].std():.3f} {(gx[s]>0.10).mean()*100:5.1f}%")
    return a, g, src

def contrast_at(g, x0, y0, x1, y1, txt, label):
    reg = g[y0:y1, x0:x1]
    lo = np.quantile(reg, .10); hi = np.quantile(reg, .90)
    def lin(c): return c*12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
    r = (lin(max(hi,lin(txt)/1))+0.05)/(lin(lo)+0.05) if hi > lo else 1.0
    print(f"   {label:26} text #{txt}  bg p10 {lo:.3f} p90 {hi:.3f}  contrast {r:.2f}:1")

a1, g1, s1 = report("docs/design/html-v6/01-landing.html")
# where is .bg defined?
for pat in (r"\.bg\s*\{[^}]*\}", r"img\.bg[^{]*\{[^}]*\}"):
    for m in re.finditer(pat, s1):
        print("   CSS:", re.sub(r"\s+", " ", m.group(0))[:300])
print("   numbers on the plate (check the spec's own >=4.5:1):")
contrast_at(g1, 88, 36, 88+120, 40+34, 0xF2/255*0+ (0xF2*0.30+0xEC*0.59+0xE0*0.11)/255, "\u56de\u795e wordmark 20px")
contrast_at(g1, 1108, 40, 1280, 84, (0xB5*0.30+0xAE*0.59+0xA0*0.11)/255, "nav 15px #B5AEA0")

a2, g2, s2 = report("docs/design/html-v6/08-mobile-share.html")
for pat in (r"\.bg\s*\{[^}]*\}", r"img\.bg[^{]*\{[^}]*\}"):
    for m in re.finditer(pat, s2):
        print("   CSS:", re.sub(r"\s+", " ", m.group(0))[:300])
print("   the 140px '68' sits at left:18 top:190 -> region 18..220 x 190..340")
contrast_at(g2, 18, 190, 220, 340, (0xF6*0.30+0xF1*0.59+0xE6*0.11)/255, "'68' 140px #F6F1E6")
contrast_at(g2, 24, 44, 200, 80, (0xF2*0.30+0xEC*0.59+0xE0*0.11)/255, "header 16px")

# are the plates derivable from the 16-photo set?
print("\n=== is the landing plate just ART-01 stretched over the whole page? ===")
for n in ("ART-01", "ART-03"):
    p = f"docs/design/v6/art-sd/ui/{n}.jpg"
    if not os.path.exists(p): continue
    a = np.asarray(Image.open(p).convert("RGB"), np.float32)/255.
    pa = np.asarray(Image.fromarray((L(a)*255).astype(np.uint8)).resize((144, 271), Image.BOX), np.float32)/255.
    pl = np.asarray(Image.fromarray((L(g1)*255).astype(np.uint8)).resize((144, 271), Image.BOX), np.float32)/255.
    # correlate after normalising
    x = pa.ravel(); y = pl.ravel()
    c = np.corrcoef(x, y)[0, 1]
    print(f"   {n}: luma correlation with the plate = {c:+.3f}  (1.0 = same picture)")

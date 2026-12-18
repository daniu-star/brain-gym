# -*- coding: utf-8 -*-
"""Second pass: (a) left-38% safety-zone test from 02-placement R1/R4,
(b) grain survival through the export chain, (c) per-image lum contract."""
import os, json, glob
import numpy as np
from PIL import Image

ROOT = "docs/design/v6"

def load(p):
    im = Image.open(p).convert("RGB")
    return np.asarray(im, np.float32) / 255.0

def L(a):
    return 0.2126*a[...,0] + 0.7152*a[...,1] + 0.0722*a[...,2]

def lp(a):
    """local contrast: p95/p05 of 8px blocks inside the region."""
    g = L(a)
    h, w = g.shape
    bs = max(4, min(8, h//8, w//8))
    hh, ww = h//bs*bs, w//bs*bs
    b = g[:hh, :ww].reshape(hh//bs, bs, ww//bs, bs).transpose(0,2,1,3).reshape(-1, bs*bs)
    p95 = np.quantile(b, .95, axis=1); p05 = np.quantile(b, .05, axis=1)
    r = (p95+0.02)/(p05+0.02)
    return float(np.quantile(r, .90)), float(np.quantile(r, .50))

def hf(a):
    """high-frequency energy (grain proxy), in 0-1 luminance units."""
    g = L(a)
    gx = np.diff(g, axis=1); gy = np.diff(g, axis=0)
    return float((np.abs(gx).mean() + np.abs(gy).mean())/2)

def hf_shadow(a):
    g = L(a)
    m = g < np.quantile(g, .30)
    if m.sum() < 500: return float('nan')
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    m2 = m[:-1, 1:] & m[:-1, :-1]
    if m2.sum() < 200: return float('nan')
    return float(gx[m2].mean())

print("== A. left-38% safety zone (02-placement R1/R4: var<=.05, local contrast<=1.6) ==")
print(f"{'file':10}{'zone':>8}{'lum':>7}{'var':>7}{'loc p90':>9}{'verdict':>10}")
for p in sorted(glob.glob(sorted(glob.glob(os.path.join(ROOT, 'art', 'ui', 'ART-*.*')))[0].rsplit('/',1)[0]+'/ART-*.*')):
    n = os.path.basename(p)
    if not n.endswith('.jpg'): continue
    a = load(p); g = L(a)
    h, w = g.shape
    z = a[:, :int(w*0.38)]
    gz = L(z)
    v = float(gz.var()); p90, p50 = lp(z)
    bad = []
    if v > .05: bad.append('var')
    if p90 > 1.6: bad.append('contrast')
    verdict = 'FAIL:' + '+'.join(bad) if bad else 'ok'
    print(f"{n:10}{'l38':>8}{gz.mean():7.3f}{v:7.3f}{p90:9.2f}{verdict:>10}")

print("\n== B. grain survival through the chain (raw -> grade -> ui) ==")
print(f"{'id':8}{'raw':>9}{'grade':>9}{'ui':>9}{'retained':>10}")
for i in range(1, 17):
    k = f"V6-{i:02d}"
    rp = os.path.join(ROOT, 'art', 'raw', k + '.png')
    gp = os.path.join(ROOT, 'art', 'grade', k + '.jpg')
    up = os.path.join(ROOT, 'art', 'ui', f"ART-{i:02d}.jpg")
    vals = []
    for pth in (rp, gp, up):
        vals.append(hf(load(pth)) if os.path.exists(pth) else float('nan'))
    ret = vals[2]/vals[0]*100 if vals[0] and not np.isnan(vals[0]) else float('nan')
    print(f"{k:8}{vals[0]:9.4f}{vals[1]:9.4f}{vals[2]:9.4f}{ret:9.1f}%")

print("\n== C. paper-version lum contract (spec: paper .44-.58 / night .28-.40) ==")
for i in range(1, 17):
    p = os.path.join(ROOT, 'art', 'ui', f"ART-{i:02d}.jpg")
    g = L(load(p)); m = float(g.mean())
    tag = 'night' if m <= .40 else ('paper' if m <= .58 else 'HOT')
    print(f"ART-{i:02d} mean {m:.3f} {tag}")

print("\n== D. does the brightest mass sit upper-left 35deg? (spec 2: x18% y6%) ==")
for i in range(1, 17):
    p = os.path.join(ROOT, 'art', 'ui', f"ART-{i:02d}.jpg")
    g = L(load(p)); h, w = g.shape
    thr = np.quantile(g, .97)
    m = g >= thr
    ys, xs = np.nonzero(m)
    print(f"ART-{i:02d} bright-p97 centroid x{ xs.mean()/w:5.2f} y{ys.mean()/h:5.2f}  share {m.mean()*100:5.1f}%")

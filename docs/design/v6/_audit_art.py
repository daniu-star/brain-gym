# -*- coding: utf-8 -*-
"""Art-review numeric audit for v6 (16 raw + 16 graded + 16 UI crops).
Measures: composition centroid, bilateral symmetry, light-source count,
colour temperature spread, hue share, saturation cap violations, grain,
local contrast, crop-induced detail loss.
"""
import os, json, glob
import numpy as np
from PIL import Image

ROOT = "docs/design/v6"
SETS = {
    "raw": os.path.join(ROOT, "art", "raw"),
    "grade": os.path.join(ROOT, "art", "grade"),
    "ui": os.path.join(ROOT, "art", "ui"),
}

def load(p, size=512):
    im = Image.open(p).convert("RGB")
    w, h = im.size
    im = im.resize((size, max(1, int(round(size * h / w)))), Image.BILINEAR)
    return np.asarray(im, np.float32) / 255.0, w, h

def lum(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]

def sat(a):
    mx = a.max(2); mn = a.min(2)
    return np.where(mx > 1e-6, (mx - mn) / np.maximum(mx, 1e-6), 0)

def hue(a):
    mx = a.max(2); mn = a.min(2); d = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.zeros_like(mx)
    m = d > 1e-6
    idx = m & (mx == r); h[idx] = ((g - b)[idx] / d[idx]) % 6
    idx = m & (mx == g); h[idx] = ((b - r)[idx] / d[idx]) + 2
    idx = m & (mx == b); h[idx] = ((r - g)[idx] / d[idx]) + 4
    return h * 60.0

def centroid(L):
    h, w = L.shape
    y = np.arange(h)[:, None] * np.ones((1, w))
    x = np.ones((h, 1)) * np.arange(w)[None, :]
    W = L / max(L.sum(), 1e-9)
    return float((W * x).sum() / w), float((W * y).sum() / h)

def symmetry(L):
    """1.0 = perfectly mirror-symmetric (bad: AI tell)."""
    Lf = L[:, ::-1]
    den = (L.std() + 1e-6)
    return float(1.0 - np.abs(L - Lf).mean() / den)

def light_sources(L, frac=0.90):
    """count distinct bright blobs above a high percentile."""
    h, w = L.shape
    thr = np.quantile(L, frac)
    m = (L >= thr).astype(np.uint8)
    # cheap connected components (4-neighbour flood fill)
    seen = np.zeros_like(m)
    blobs = []
    ys, xs = np.nonzero(m)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]; seen[y0, x0] = 1; pts = []
        while stack:
            y, x = stack.pop(); pts.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = 1; stack.append((ny, nx))
        blobs.append(len(pts))
    blobs = sorted(blobs, reverse=True)
    big = [b for b in blobs if b > (h * w) * 0.002]
    return len(big), (big[0] / (h * w) if big else 0.0)

def grain(L):
    """high-frequency energy in shadows as a proxy for real film grain."""
    sh = L[L < np.quantile(L, 0.35)]
    if sh.size < 64:
        return 0.0
    gx = np.abs(np.diff(L, axis=1))
    gy = np.abs(np.diff(L, axis=0))
    return float((gx.mean() + gy.mean()) / 2)

def laplacian_var(L):
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], np.float32)
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(L, (3, 3))
    out = np.einsum("ijkl,kl->ij", v, k)
    return float(out.var())

def temp(a):
    """Crude warm/cool: (R-B) mean, scaled 0..1."""
    return float(((a[..., 0] - a[..., 2]).mean() + 1) / 2)

def hue_share(a):
    s = sat(a); h = hue(a)
    m = s > 0.12
    if m.sum() < 100:
        return {}
    hh = h[m]
    bins = {"amber 15-40": ((hh >= 15) & (hh < 40)),
            "teal 165-195": ((hh >= 165) & (hh < 195)),
            "green 40-165": ((hh >= 40) & (hh < 165)),
            "blue 195-260": ((hh >= 195) & (hh < 260)),
            "violet 260-320": ((hh >= 260) & (hh < 320)),
            "red 320-360/0-15": ((hh >= 320) | (hh < 15))}
    return {k: round(float(v.mean()), 3) for k, v in bins.items()}

rows = []
for st, d in SETS.items():
    for p in sorted(glob.glob(os.path.join(d, "V6-*.*")) + glob.glob(os.path.join(d, "ART-*.*"))):
        if os.path.splitext(p)[1].lower() not in (".jpg", ".jpeg", ".png"):
            continue
        key = os.path.basename(p)
        a, w, h = load(p)
        L = lum(a); s = sat(a)
        cx, cy = centroid(L)
        nsrc, big = light_sources(L)
        rows.append(dict(
            set=st, file=key, w=w, h=h, ratio=round(w / h, 3),
            lum=round(float(L.mean()), 3),
            p05=round(float(np.quantile(L, .05)), 3),
            p95=round(float(np.quantile(L, .95)), 3),
            std=round(float(L.std()), 3),
            sat=round(float(s.mean()), 3),
            sat_p99=round(float(np.quantile(s, .99)), 3),
            hi_sat_pct=round(float((s > 0.55).mean()) * 100, 2),
            cx=round(cx, 3), cy=round(cy, 3),
            sym=round(symmetry(L), 3),
            nsrc=nsrc, biggest=round(big, 3),
            grain=round(grain(L), 4),
            lap=round(laplacian_var(L), 2),
            temp=round(temp(a), 3),
            hue=hue_share(a),
        ))

json.dump(rows, open(os.path.join(ROOT, "_audit_art.json"), "w"), ensure_ascii=False, indent=1)

# ---- compact console report: raw set ----
raw = [r for r in rows if r["set"] == "raw"]
raw = [r for r in raw if r["file"].startswith("V6-")]
print("== RAW 16 : the 'same morning' test ==")
print(f"{'id':8}{'ratio':>6}{'lum':>6}{'std':>6}{'sat':>6}{'cx':>6}{'cy':>6}{'sym':>6}{'src':>4}{'grain':>7}{'lap':>8}{'temp':>6}")
for r in raw:
    print(f"{r['file']:8}{r['ratio']:>6}{r['lum']:>6}{r['std']:>6}{r['sat']:>6}{r['cx']:>6}{r['cy']:>6}{r['sym']:>6}{r['nsrc']:>4}{r['grain']:>7}{r['lap']:>8}{r['temp']:>6}")

def agg(key):
    v = np.array([r[key] for r in raw], np.float32)
    return round(float(v.mean()), 3), round(float(v.std()), 3), round(float(v.min()), 3), round(float(v.max()), 3)

print("\n== spread across the 16 (mean / sd / min / max) ==")
for k in ("lum", "std", "sat", "cx", "cy", "sym", "grain", "string" if False else "lap", "temp"):
    print(f"{k:8}", agg(k))

print("\n== hue share per image (raw) ==")
for r in raw:
    h = r["hue"]
    tot_warm = h.get("amber 15-40", 0)
    tot_teal = h.get("teal 165-195", 0)
    other = 1 - tot_warm - tot_teal
    print(f"{r['file']:8} amber {tot_warm:5.2f} teal {tot_teal:5.2f} other {other:5.2f}  green {h.get('green 40-165',0):.2f} violet {h.get('violet 260-320',0):.2f}")

print("\n== UI set: crop detail loss vs grade ==")
gr = {r["file"]: r for r in rows if r["set"] == "grade"}
for r in rows:
    if r["set"] != "ui":
        continue
    base = gr.get(r["file"])
    if base:
        print(f"{r['file']:10} {r['w']}x{r['h']:<6} lap {base['lap']:8.1f} -> {r['lap']:8.1f} ({r['lap']/max(base['lap'],1e-6):5.2f}x) sat {r['sat']:.3f} cx {r['cx']:.2f}")

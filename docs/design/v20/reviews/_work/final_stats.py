#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Final numbers: (a) blur() usage inventory per page, (b) gradient layer amplitude
(stop-to-stop dL* and dHue from computed styles), (c) ambient hue span of flat areas.
ASCII output. Run: python D:/健脑/docs/design/v20/reviews/_work/final_stats.py
"""
import io, os, re, glob, colorsys, json
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))

# ---------- (a) blur( inventory from source files ----------
def blur_inventory():
    print("== blur() occurrences in source ==")
    for tag, pat in [("v18 css", [os.path.join(DES, "v18", "src", "*.css")]),
                     ("v18 pages", [os.path.join(DES, "v18", "out", "*.html")]),
                     ("v10 pages", [os.path.join(DES, "html-v10", "*.html")])]:
        tot = 0
        vals = []
        for g in pat:
            for f in glob.glob(g):
                s = io.open(f, encoding="utf-8", errors="replace").read()
                for m in re.finditer(r"blur\((\d+(?:\.\d+)?)px\)", s):
                    vals.append(float(m.group(1))); tot += 1
        print("%-10s n=%-4d values=%s" % (tag, tot, sorted(set(vals))[:12]))

    print("== blur assets referenced by pages ==")
    for tag, g in [("v18", os.path.join(DES, "v18", "out", "*.html")),
                   ("v10", os.path.join(DES, "html-v10", "*.html"))]:
        for f in sorted(glob.glob(g)):
            s = io.open(f, encoding="utf-8", errors="replace").read()
            n = s.count("assets/blur/") + s.count("blur-")
            print("  ", tag, os.path.basename(f), "blur-asset refs:", n)

# ---------- (b) gradient amplitude from computed styles ----------
JS = r"""
() => {
  const out=[];
  for(const e of document.querySelectorAll('*')){
    const bgi=getComputedStyle(e).backgroundImage||'';
    if(!/gradient\(/.test(bgi))continue;
    out.push(bgi);
  }
  return out;
}
"""
COLRE = re.compile(r"rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)|#([0-9a-fA-F]{3,8})")


def parse_cols(s):
    cols = []
    for m in COLRE.finditer(s):
        if m.group(5):
            h = m.group(5)
            if len(h) == 3:
                h = "".join(c * 2 for c in h)
            r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
            a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        else:
            r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
            a = float(m.group(4)) if m.group(4) else 1.0
        cols.append((r, g, b, a))
    return cols


def lum(c):
    r, g, b = [x / 255.0 for x in c[:3]]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def Lstar(c):
    y = lum(c)
    return 116 * (y ** (1 / 3)) - 16 if y > 0.008856 else 903.3 * y


def hue(c):
    h, s, v = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
    return h * 360, s


def grad_amp(layers):
    dl, dh, alphas, n = [], [], [], 0
    for bg in layers:
        for part in re.split(r"(?<=[)])[,]\s*(?=(?:rgba?|#))", bg):
            pass
        cols = parse_cols(bg)
        n += len(cols)
        for c in cols:
            alphas.append(c[3])
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                dl.append(abs(Lstar(cols[i]) - Lstar(cols[j])))
                h1, s1 = hue(cols[i]); h2, s2 = hue(cols[j])
                if s1 > .12 and s2 > .12:
                    d = abs(h1 - h2); d = min(d, 360 - d)
                    dh.append(d)
    return dict(layers=len(layers), stops=n, maxdL=round(max(dl), 1) if dl else 0,
                meddL=round(float(np.median(dl)), 1) if dl else 0,
                maxdHue=round(max(dh), 1) if dh else 0,
                meddHue=round(float(np.median(dh)), 1) if dh else 0,
                a_max=round(max(alphas), 2) if alphas else 0,
                a_med=round(float(np.median(alphas)), 2) if alphas else 0)


# ---------- (c) ambient hue span of flat areas ----------
def ambient(png):
    a = np.asarray(Image.open(png).convert("RGB")).astype(np.float64)
    L = np.where(a.max(2) / 255 > 0.008856,
                 116 * ((a.max(2) / 255) ** (1 / 3)) - 16, 903.3 * (a.max(2) / 255))
    h, w = L.shape
    k = 15
    pad = np.pad(L, k // 2, mode="edge")
    ii = pad.cumsum(0).cumsum(1); ii = np.pad(ii, ((1, 0), (1, 0)))
    s2 = (ii[k:k + h, k:k + w] - ii[0:h, k:k + w] - ii[k:k + h, 0:w] + ii[0:h, 0:w]) / (k * k)
    m = s2
    ii2 = np.pad((L * L).__array__() if hasattr(L * L, '__array__') else (L * L), k // 2, mode="edge").cumsum(0).cumsum(1)
    ii2 = np.pad(ii2, ((1, 0), (1, 0)))
    m2 = (ii2[k:k + h, k:k + w] - ii2[0:h, k:k + w] - ii2[k:k + h, 0:w] + ii2[0:h, 0:w]) / (k * k)
    sd = np.sqrt(np.maximum(m2 - m * m, 0))
    flat = sd < 1.2
    px = a[flat]
    mx = px.max(1); mn = px.min(1)
    d = mx - mn
    sat = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    sel = (sat > .05) & (mx > 20)
    if sel.sum() < 2000:
        return 0, 0
    mxv = px[sel] / 255.0
    hh = np.zeros(len(mxv))
    r, g, b = mxv[:, 0], mxv[:, 1], mxv[:, 2]
    mx3 = mxv.max(1); mn3 = mxv.min(1); d3 = mx3 - mn3
    msk = d3 > 1e-6
    idx = msk & (mx3 == r); hh[idx] = ((g[idx] - b[idx]) / d3[idx]) % 6
    idx = msk & (mx3 == g) & (mx3 != r); hh[idx] = (b[idx] - r[idx]) / d3[idx] + 2
    idx = msk & (mx3 == b) & (mx3 != r) & (mx3 != g); hh[idx] = (r[idx] - g[idx]) / d3[idx] + 4
    hh = hh * 60
    hs = np.sort(hh)
    gaps = np.diff(np.concatenate([hs, [hs[0] + 360]]))
    return round(float(360 - gaps.max()), 1), round(float(np.median(sat[sel])), 3)


blur_inventory()

print("\n== gradient amplitude (computed styles) ==")
from playwright.sync_api import sync_playwright as sp
with sp() as p:
    br = p.chromium.launch()
    for ver, files in [("v18", sorted(glob.glob(os.path.join(DES, "v18", "out", "*.html")))),
                       ("v10", sorted(glob.glob(os.path.join(DES, "html-v10", "0[1-6]*.html"))
                                      + glob.glob(os.path.join(DES, "html-v10", "1[0-7]*.html"))))]:
        for f in files:
            pg = br.new_page(viewport={"width": 1440, "height": 900})
            pg.goto("file:///" + f.replace("\\", "/"))
            pg.wait_for_timeout(250)
            layers = pg.evaluate(JS)
            g = grad_amp(layers)
            print(ver, os.path.basename(f), json.dumps(g))
            pg.close()
    br.close()

print("\n== ambient hue span (flat areas only) ==")
for tag, g in [("v18", os.path.join(DES, "v18", "shots", "*.png")),
               ("v10", os.path.join(WORK, "shots_v10", "*.png"))]:
    for f in sorted(glob.glob(g)):
        if os.path.basename(f).startswith("_"):
            continue
        hs, sat = ambient(f)
        print(tag, os.path.basename(f), "hue_span=", hs, "median_sat=", sat)

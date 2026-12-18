#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Second pass: corner luminance, gradient layer count, hue span, blur inventory.
Run: python D:/健脑/docs/design/v20/reviews/_work/corner_grad.py
Prints ASCII only.
"""
import os, glob, json, io, numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))
PAGES = sorted(glob.glob(os.path.join(DES, "v18", "out", "*.html")))
V10 = sorted([p for p in glob.glob(os.path.join(DES, "html-v10", "*.html"))
              if os.path.basename(p)[:2].isdigit() and "shot" not in p])[:10]

JS = r"""
() => {
  const g = [], out = {grad:0, stops:[], backdrop:0, blurMax:0, blur:0, nodes:0};
  document.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (r.width * r.height < 30000) return;
    out.nodes++;
    const bg = cs.backgroundImage || '';
    if (bg.includes('gradient')) {
      out.grad++;
      if (/blur/.test(cs.filter)) out.blur++;
      out.blurMax = Math.max(out.blurMax, parseFloat((cs.filter.match(/blur\(([\d.]+)px\)/) || [0, 0])[1]));
      const m = bg.match(/rgba?\([^)]*\)|#[0-9a-f]{3,8}/gi) || [];
      m.forEach(c => out.stops.push(c));
    }
    if (cs.backdropFilter && cs.backdropFilter !== 'none') out.backdrop++;
  });
  return out;
}
"""

def hsv(hexs):
    out = []
    for h in hexs:
        h = h.strip()
        if h.startswith('#'):
            if len(h) == 4: h = '#' + ''.join(c * 2 for c in h[1:])
            r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
        else:
            v = [float(x) for x in h[h.find('(') + 1:h.find(')')].replace('/', ',').split(',')]
            r, g, b = v[0] / 255, v[1] / 255, v[2] / 255
            a = v[3] if len(v) > 3 else 1.0
            if a < 0.25: continue
        mx, mn = max(r, g, b), min(r, g, b)
        if mx - mn < 0.02: continue
        d = mx - mn
        hh = (60 * ((g - b) / d) if mx == r else 60 * (2 + (b - r) / d) if mx == g else 60 * (4 + (r - g) / d))
        out.append((hh % 360, (mx - mn) / mx))
    return out

def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16

print("page,corners_TL,TR,BL,BR,corner_spread,grad_layers,filter_blur_cnt,blur_max,backdrop,hue_span,sat")
with sync_playwright() as p:
    br = p.chromium.launch(args=["--force-color-profile=srgb"])
    for path in PAGES + V10:
        pg = br.new_page(viewport={"width": 1440, "height": 900})
        pg.goto("file:///" + path.replace("\\", "/"))
        pg.wait_for_timeout(700)
        d = pg.evaluate(JS)
        pg.screenshot(path=os.path.join(WORK, "_tmp.png"))
        pg.close()
        L = lab_L(np.asarray(Image.open(os.path.join(WORK, "_tmp.png")).convert("RGB")))
        H, W = L.shape
        k = int(min(H, W) * 0.12)
        cs = [L[:k, :k].mean(), L[:k, -k:].mean(), L[-k:, :k].mean(), L[-k:, -k:].mean()]
        hs = hsv(d["stops"])
        span = 0.0
        if len(hs) > 1:
            a = np.array([h for h, s in hs])
            span = float(np.percentile(a, 95) - np.percentile(a, 5))
            span = min(span, 360 - span)
        sat = float(np.mean([s for h, s in hs])) if hs else 0.0
        print("%s,%.1f,%.1f,%.1f,%.1f,%.1f,%d,%d,%.1f,%d,%.0f,%.2f" % (
            os.path.basename(path)[:16], cs[0], cs[1], cs[2], cs[3],
            max(cs) - min(cs), d["grad"], d["blur"], d["blurMax"], d["backdrop"], span, sat))
    br.close()

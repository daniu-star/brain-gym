#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Per-gradient-declaration luminance drop: how many L* does one gradient actually travel.
Run: python D:/健脑/docs/design/v20/reviews/_work/grad_dL.py
Prints ASCII only.
"""
import os, glob, numpy as np
from playwright.sync_api import sync_playwright

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))

JS = r"""
() => {
  const out = [];
  document.querySelectorAll('*').forEach(el => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    if (r.width * r.height < 30000) return;
    const bg = cs.backgroundImage || '';
    if (!bg.includes('gradient')) return;
    const cols = bg.match(/rgba?\([^)]*\)/gi) || [];
    if (cols.length < 2) return;
    out.push(cols);
  });
  return out;
}
"""

def to_L(s):
    v = [float(x) for x in s[s.find('(') + 1:s.find(')')].replace('/', ',').split(',')]
    a = v[3] if len(v) > 3 else 1.0
    c = np.array(v[:3]) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[1] - 16, a

print("page,grad_decls,mean_abs_dL,max_abs_dL,n_dL_gt30,n_dL_gt50")
with sync_playwright() as p:
    br = p.chromium.launch(args=["--force-color-profile=srgb"])
    for path in sorted(glob.glob(os.path.join(DES, "v18", "out", "*.html"))) + \
                sorted([q for q in glob.glob(os.path.join(DES, "html-v10", "*.html"))
                        if os.path.basename(q)[:2].isdigit()])[:10]:
        pg = br.new_page(viewport={"width": 1440, "height": 900})
        pg.goto("file:///" + path.replace("\\", "/"))
        pg.wait_for_timeout(600)
        decs = pg.evaluate(JS)
        pg.close()
        ds = []
        for cols in decs:
            Ls = [to_L(c)[0] for c in cols if to_L(c)[1] >= 0.2]
            if len(Ls) >= 2:
                ds.append(max(Ls) - min(Ls))
        if not ds:
            print("%s,0,0,0,0,0" % os.path.basename(path)[:16])
            continue
        print("%s,%d,%.1f,%.1f,%d,%d" % (os.path.basename(path)[:16], len(ds),
              float(np.mean(ds)), float(np.max(ds)),
              int(sum(1 for d in ds if d > 30)), int(sum(1 for d in ds if d > 50))))
    br.close()

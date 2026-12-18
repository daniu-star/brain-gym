#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Panel-edge lift: L* profile across a panel's top edge (-5..+7 px). ASCII only.
Run: python D:/健脑/docs/design/v20/reviews/_work/edge_lift.py
"""
import os, numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))
V18 = os.path.join(DES, "v18")
V10 = os.path.join(DES, "html-v10")


def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


def profile(L, x0, x1, y0, name):
    xs = slice(int(x0), int(x1))
    vals = [(y, round(float(L[y, xs].mean()), 1)) for y in range(int(y0) - 5, int(y0) + 7)]
    print(name, "top edge y=%d" % y0)
    print("   " + "  ".join("%+d:%.1f" % (y - y0, v) for y, v in vals))
    a = np.array([v for _, v in vals])
    print("   lift = %.1f L*" % (a.max() - a.min()))


JOBS = [
    ("v18 02-today", os.path.join(V18, "shots", "02-today.png"),
     os.path.join(V18, "out", "02-today.html"), ".block", 0, 900, 0),
    ("v18 11-train", os.path.join(V18, "shots", "11-train.png"),
     os.path.join(V18, "out", "11-train.html"), ".card", 0, 900, 0),
    ("v18 04-evidence", os.path.join(V18, "shots", "04-evidence.png"),
     os.path.join(V18, "out", "04-evidence.html"), "section,article,.block", 1, 900, 0),
    ("v10 01-landing", os.path.join(WORK, "shots_v10", "01-landing.png"),
     os.path.join(V10, "01-landing.html"), "div[style*='rgba(20,18,24,.52)']", 0, 900, 0),
    ("v10 16-coach", os.path.join(WORK, "shots_v10", "16-coach.png"),
     os.path.join(V10, "16-coach.html"), "div[style*='rgba(20,18,24,.52)']", 0, 900, 0),
]

with sync_playwright() as p:
    br = p.chromium.launch()
    for name, png, html, sel, idx, vh, _ in JOBS:
        if not (os.path.exists(png) and os.path.exists(html)):
            print("MISS", name, png, html)
            continue
        L = lab_L(np.asarray(Image.open(png).convert("RGB")))
        pg = br.new_page(viewport={"width": 1440, "height": vh})
        pg.goto("file:///" + html.replace("\\", "/"))
        pg.wait_for_timeout(400)
        r = pg.evaluate("""([sel,idx])=>{const e=document.querySelectorAll(sel)[idx];if(!e)return null;
             const b=e.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height,
             bf:getComputedStyle(e).backdropFilter, bgi:getComputedStyle(e).backgroundImage.slice(0,80)};}""",
                        [sel, idx])
        print(name, sel, "->", r)
        if r and 6 < r["y"] < L.shape[0] - 8:
            profile(L, r["x"] + 8, min(r["x"] + r["w"] - 8, L.shape[1] - 1), r["y"],
                    "%s %s" % (name, sel))
        pg.close()
    br.close()

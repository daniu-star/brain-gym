#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render v10 self-contained pages to PNG so they can be measured numerically.

Run:  python D:/健脑/docs/design/v20/reviews/_work/render_v10.py
Out:  D:/健脑/docs/design/v20/reviews/_work/shots_v10/*.png
"""
import io, os, re, sys
from playwright.sync_api import sync_playwright

ROOT = r"D:\健脑\docs\design"
SRC = os.path.join(ROOT, "html-v10")
OUT = os.path.join(ROOT, "v20", "reviews", "_work", "shots_v10")
os.makedirs(OUT, exist_ok=True)

pages = ["01-landing", "02-today", "03-settlement", "04-trend", "05-evidence",
         "06-ai", "10-assistant", "15-explain", "16-coach", "17-refuse"]

def dims(path):
    s = io.open(path, encoding="utf-8", errors="replace").read()
    m = re.search(r'<body style="width:(\d+)px;height:(\d+)px"', s)
    return (int(m.group(1)), int(m.group(2))) if m else (1440, 900)

with sync_playwright() as p:
    b = p.chromium.launch(args=["--force-color-profile=srgb", "--font-render-hinting=none"])
    for name in pages:
        f = os.path.join(SRC, name + ".html")
        w, h = dims(f)
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto("file:///" + f.replace("\\", "/"))
        pg.wait_for_timeout(700)
        pg.evaluate("() => { document.querySelectorAll('*').forEach(e=>{e.style.animationPlayState='paused'}) }")
        pg.screenshot(path=os.path.join(OUT, name + ".png"))
        print("shot", name, w, h)
        pg.close()
    b.close()

"""把每屏渲染成「无文字底图」，供 Ardot 作 IMAGE fill 铺底。
文字全部透明、边框与阴影保留 —— 这样 Ardot 里文字图层压在底图上，不会重影。
"""
import io, os, re, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
BG = os.path.join(ROOT, "flat", "bg")
os.makedirs(BG, exist_ok=True)

HIDE = """
*{ -webkit-text-fill-color:transparent !important; color:transparent !important;
   text-shadow:none !important; }
"""

PAGES = [
    ("00-cover", 1440, 900), ("01-landing", 1440, 3674), ("02-today", 1440, 900),
    ("03-trend", 1440, 900), ("04-evidence", 1440, 900), ("05-ai", 1440, 900),
    ("07-mobile", 390, 844), ("08-switch", 1440, 900), ("11-train", 1440, 900),
    ("12-flanker", 1440, 900), ("13-nback", 1440, 900), ("14-settle", 1440, 900),
]

FILTER=[a for a in sys.argv[1:] if not a.startswith("-")]

with sync_playwright() as p:
    br = p.chromium.launch()
    for name, w, h in PAGES:
        if FILTER and name not in FILTER:
            continue
        pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(OUT, name + ".html").replace("\\", "/"))
        pg.wait_for_timeout(700)
        pg.add_style_tag(content=HIDE)
        pg.wait_for_timeout(120)
        dst = os.path.join(BG, name + ".png")
        el = pg.query_selector(".screen")
        if el:
            el.screenshot(path=dst)
        else:
            pg.screenshot(path=dst, clip={"x": 0, "y": 0, "width": w, "height": h})
        print(name, os.path.getsize(dst))
        pg.close()
    br.close()
print("done")

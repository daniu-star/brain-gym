# -*- coding: utf-8 -*-
"""把 11 屏的实现截图拼成一张看板总览图（用于交付与回归目视）。

用法：
    python tools/contact_sheet.py            # 输出 C:/tmp/v20/contact.png
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.environ.get("WEB_URL", "http://127.0.0.1:8011")
OUT = os.environ.get("SHEET_OUT", "C:/tmp/v20/contact.png")

# 屏 -> (路由, 视口) —— 与看板栅格同序，拼出来的图和设计稿 66:1 同构
ORDER = [
    ("01-landing", "/", (1440, 2010)),
    ("00-cover", "/cover", (1440, 900)),
    ("07-mobile", "/m", (390, 844)),
    ("02-today", "/today", (1440, 900)),
    ("03-trend", "/trend", (1440, 900)),
    ("05-ai", "/ai", (1440, 900)),
    ("11-train", "/train", (1440, 900)),
    ("08-switch", "/train/switch", (1440, 900)),
    ("13-nback", "/assess", (1440, 900)),
    ("12-flanker", "/train/flanker", (1440, 900)),
    ("14-settle", "/result/demo", (1440, 900)),
]

COLS = [(0, 0), (1500, 0), (3000, 0), (4500, 0)]  # 每格 1440 宽 + 60 缝
ROW_Y = [0, 1280, 2560]
CANVAS = (6060, 3580)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    shots = {}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, route, (w, h) in ORDER:
            page = browser.new_page(viewport={"width": w, "height": h},
                                   device_scale_factor=1)
            page.add_init_script("localStorage.setItem('resnap.consent','1')")
            page.goto(WEB + "/#" + route, wait_until="networkidle", timeout=45000)
            try:
                page.wait_for_function("document.documentElement.dataset.ready === '1'",
                                       timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(250)
            path = f"C:/tmp/v20/sheet_{name}.png"
            page.screenshot(path=path, clip={"x": 0, "y": 0, "width": w, "height": h})
            shots[name] = path
            page.close()
        browser.close()

    canvas = Image.new("RGB", CANVAS, (14, 13, 12))
    # 与设计稿同布局：左列落地页，右侧 3×3，手机在第二列第四行
    pos = {
        "01-landing": (0, 0),
        "00-cover": (1500, 0), "02-today": (3000, 0), "03-trend": (4500, 0),
        "05-ai": (1500, 1280), "08-switch": (3000, 1280), "11-train": (4500, 1280),
        "13-nback": (1500, 2560), "12-flanker": (3000, 2560), "14-settle": (4500, 2560),
        "07-mobile": (525, 2560),
    }
    d = ImageDraw.Draw(canvas)
    for name, (x, y) in pos.items():
        im = Image.open(shots[name]).convert("RGB")
        canvas.paste(im, (x + 60, y + 60))
        d.rectangle([x + 60 - 1, y + 60 - 1, x + 60 + im.width, y + 60 + im.height],
                    outline=(255, 226, 186))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    canvas.save(OUT)
    print(f"看板总览 → {OUT}  {canvas.size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

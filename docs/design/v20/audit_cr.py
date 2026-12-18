# -*- coding: utf-8 -*-
"""对比度体检：不用浏览器，直接在截图像素上量每个文字块。

做法：从 out/*.html 用 playwright 取每个含文本元素的矩形 + 字号 + 颜色，
     回到同尺寸截图里，把矩形内「离文字颜色最远」的像素当背景（= 真实背景），
     计算 WCAG 对比度。这样照片、渐变、玻璃都算进去了。
输出 audit/cr.json + audit/cr-report.txt（UTF-8）。
"""
import io
import json
import os

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
SHOTS = os.path.join(ROOT, "shots")
DST = os.path.join(ROOT, "audit")

PAGES = [
    ("00-cover", 1440, 900), ("01-landing", 1440, 3674), ("02-today", 1440, 900),
    ("03-trend", 1440, 900), ("04-evidence", 1440, 900), ("05-ai", 1440, 900),
    ("07-mobile", 390, 844), ("08-switch", 1440, 900), ("11-train", 1440, 900),
    ("12-flanker", 1440, 900), ("13-nback", 1440, 900), ("14-settle", 1440, 900),
]

JS = r"""
() => {
  const out = [];
  const isText = el => {
    for (const n of el.childNodes) if (n.nodeType === 3 && n.textContent.trim().length) return true;
    return false;
  };
  for (const el of document.querySelectorAll('body *')) {
    if (!isText(el)) continue;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < .05) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 6 || r.height < 6) continue;
    const txt = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
    out.push({t: txt.slice(0, 34), x: Math.round(r.left), y: Math.round(r.top),
              w: Math.round(r.width), h: Math.round(r.height),
              fs: parseFloat(cs.fontSize), color: cs.color});
  }
  return out;
}
"""


def lum(rgb):
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def cr(a, b):
    la, lb = lum(a), lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def parse_rgb(s):
    n = [int(float(v)) for v in s.replace("rgba(", "").replace("rgb(", "").replace(")", "").split(",")[:3]]
    return tuple(n)


res = {}
with sync_playwright() as p:
    br = p.chromium.launch()
    for name, w, h in PAGES:
        pg = br.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto("file:///" + os.path.join(OUT, name + ".html").replace("\\", "/"))
        pg.wait_for_timeout(500)
        pg.evaluate("() => { document.body.classList.add('js-motion'); "
                    "document.querySelectorAll('[data-reveal]').forEach(e=>e.classList.add('is-in')); }")
        pg.wait_for_timeout(100)
        els = pg.evaluate(JS)
        pg.close()

        im = np.asarray(Image.open(os.path.join(SHOTS, name + ".png")).convert("RGB")).astype(np.int16)
        rows = []
        for e in els:
            x0, y0 = max(0, e["x"]), max(0, e["y"])
            x1, y1 = min(im.shape[1], e["x"] + e["w"]), min(im.shape[0], e["y"] + e["h"])
            if x1 - x0 < 6 or y1 - y0 < 6:
                continue
            box = im[y0:y1, x0:x1].reshape(-1, 3)
            fg = parse_rgb(e["color"])
            # 背景 = 与字色最远的 25% 像素的中位；字形自身被排除
            d = np.abs(box - np.array(fg)).sum(1)
            k = max(6, int(len(d) * 0.25))
            bg = np.median(box[np.argsort(d)[-k:]], axis=0)
            row = dict(e)
            row["cr"] = round(float(cr(fg, bg)), 2)
            row["need"] = 3.0 if e["fs"] >= 20 else 4.5
            rows.append(row)
        bad = [r for r in rows if r["cr"] < r["need"]]
        res[name] = rows
        print("%-12s n=%3d bad=%2d min=%.2f" % (name, len(rows), len(bad), min([r["cr"] for r in rows] or [99])))
    br.close()

json.dump(res, io.open(os.path.join(DST, "cr.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

o = io.open(os.path.join(DST, "cr-report.txt"), "w", encoding="utf-8")
for k, v in res.items():
    bad = [r for r in v if r["cr"] < r["need"]]
    o.write("### %s  bad %d / %d\n" % (k, len(bad), len(v)))
    for r in sorted(bad, key=lambda z: z["cr"])[:12]:
        o.write("  CR %.2f (need %.1f) fs=%d %s @[%d,%d] %s\n"
                % (r["cr"], r["need"], r["fs"], r["color"], r["x"], r["y"], r["t"]))
o.close()
print("saved audit/cr.json + cr-report.txt")

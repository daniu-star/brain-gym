#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DOM computed-style audit: photo coverage, glass (backdrop-filter) count+area+radius,
gradient layers, shadow blur, palette size. ASCII output only.

Run: python D:/健脑/docs/design/v20/reviews/_work/dom_audit.py
"""
import io, os, json
from playwright.sync_api import sync_playwright

DES = r"D:\健脑\docs\design"
JOBS = []
for n in ["00-cover", "01-landing", "02-today", "03-trend", "04-evidence", "05-ai",
          "07-mobile", "08-switch", "11-train", "12-flanker", "13-nback",
          "14-settle", "15-effects"]:
    JOBS.append(("v18", os.path.join(DES, "v18", "out", n + ".html")))
for n in ["01-landing", "02-today", "03-settlement", "04-trend", "05-evidence",
          "06-ai", "10-assistant", "15-explain", "17-refuse"]:
    JOBS.append(("v10", os.path.join(DES, "html-v10", n + ".html")))

JS = r"""
() => {
  const W = document.documentElement.clientWidth, H = document.documentElement.clientHeight;
  const vpArea = W * H;
  const all = [...document.querySelectorAll('*')];
  let photoArea = 0, photoN = 0;
  let glassArea = 0, glassN = 0, blurSum = 0, blurMax = 0;
  let gradLayers = 0, gradEls = 0, hueStops = [];
  let shadowBlurMax = 0, shadowN = 0;
  const fs = new Set(), col = new Set();
  let nodeN = all.length, imgTags = 0;
  for (const e of all) {
    const cs = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    const a = Math.max(0, r.width) * Math.max(0, r.height);
    const bg = cs.backgroundImage || '';
    if (/url\(/.test(bg)) { photoArea += a; photoN++; }
    if (e.tagName === 'IMG') imgTags++;
    const bf = cs.backdropFilter || cs.webkitBackdropFilter || '';
    if (bf && bf !== 'none') {
      glassArea += a; glassN++;
      const m = bf.match(/blur\(([\d.]+)px\)/);
      if (m) { const v = parseFloat(m[1]); blurSum += v; blurMax = Math.max(blurMax, v); }
    }
    const nLay = (bg.match(/gradient\(/g) || []).length;
    if (nLay) { gradLayers += nLay; gradEls++; }
    const sh = cs.boxShadow || '';
    if (sh && sh !== 'none') {
      shadowN++;
      const re = /(\d+(?:\.\d+)?)px/g; let m2;
      while ((m2 = re.exec(sh))) { shadowBlurMax = Math.max(shadowBlurMax, parseFloat(m2[1])); }
    }
    if (e.textContent && e.children.length === 0 && e.textContent.trim()) {
      fs.add(cs.fontSize);
      col.add(cs.color);
    }
  }
  return {W, H, vpArea, photoArea, photoN, glassArea, glassN, blurSum, blurMax,
          gradLayers, gradEls, shadowBlurMax, shadowN, nodeN, imgTags,
          fsN: fs.size, colN: new Set([...col]).size,
          overflow: getComputedStyle(document.body).overflow};
}
"""

rows = []
with sync_playwright() as p:
    b = p.chromium.launch(args=["--force-color-profile=srgb"])
    for ver, f in JOBS:
        if not os.path.exists(f):
            print("MISS", ver, f); continue
        pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        pg.goto("file:///" + f.replace("\\", "/"))
        pg.wait_for_timeout(450)
        d = pg.evaluate(JS)
        d["ver"] = ver
        d["page"] = os.path.basename(f)
        d["photo_pct"] = round(100.0 * d["photoArea"] / d["vpArea"], 1)
        d["glass_pct"] = round(100.0 * d["glassArea"] / d["vpArea"], 1)
        d["blur_avg"] = round(d["blurSum"] / d["glassN"], 1) if d["glassN"] else 0
        rows.append(d)
        pg.close()
    b.close()

hdr = ["ver", "page", "photo_pct", "photoN", "glass_pct", "glassN", "blur_avg", "blurMax",
       "gradLayers", "gradEls", "shadowBlurMax", "shadowN", "nodeN", "fsN", "colN"]
print(",".join(hdr))
for r in rows:
    print(",".join(str(r.get(k, "")) for k in hdr))
io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "dom_audit.json"),
        "w", encoding="utf-8").write(json.dumps(rows, ensure_ascii=False, indent=1))

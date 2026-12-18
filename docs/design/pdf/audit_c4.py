# -*- coding: utf-8 -*-
"""C4 审计 v2：拍两张图（正常 / 文字透明），用「无文字图」取真实背景亮度。"""
import json
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8903/pdf/style-c4.html?v=2"
SHOT = "D:/健脑/docs/design/pdf/_audit_c4.png"
SHOT2 = "D:/健脑/docs/design/pdf/_audit_c4_notext.png"
PDF = "D:/健脑/docs/design/pdf/resnap-style-C4.pdf"

JS = r"""() => {
  const pages = [...document.querySelectorAll('section.page')];
  const out = [];
  pages.forEach((pg, pi) => {
    const w = document.createTreeWalker(pg, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode())) {
      const t = (n.textContent || '').trim(); if (!t) continue;
      const r = document.createRange(); r.selectNodeContents(n);
      const b = r.getBoundingClientRect();
      if (b.width < 3 || b.height < 3) continue;
      const cs = getComputedStyle(n.parentElement);
      const c = cs.color.match(/[\d.]+/g).map(Number);
      out.push({pi: pi+1, x: Math.round(b.x), y: Math.round(b.y + window.scrollY),
        w: Math.round(b.width), h: Math.round(b.height), fs: parseFloat(cs.fontSize),
        r: c[0], g: c[1], bb: c[2], a: c.length > 3 ? c[3] : 1, txt: t.slice(0, 24)});
    }
  });
  return out;
}"""

def lin(c):
    c = np.asarray(c, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

def L(rgb):
    r, g, b = lin(rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b

with sync_playwright() as pw:
    br = pw.chromium.launch()
    p = br.new_page(viewport={"width": 1440, "height": 1024})
    p.goto(URL, wait_until="load")
    p.evaluate("() => document.fonts.ready")
    p.wait_for_timeout(900)
    items = p.evaluate(JS)
    p.screenshot(path=SHOT, full_page=True)
    p.pdf(path=PDF, width="1440px", height="1024px", print_background=True,
          margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
    p.add_style_tag(content="*{color:transparent!important;text-shadow:none!important;caret-color:transparent!important}")
    p.wait_for_timeout(250)
    p.screenshot(path=SHOT2, full_page=True)
    br.close()

bg_img = np.asarray(Image.open(SHOT2).convert("RGB"), np.float32)
fg_img = np.asarray(Image.open(SHOT).convert("RGB"), np.float32)
print("shot", bg_img.shape, "items", len(items))

fails, warns, res = [], [], []
for it in items:
    y0 = it["y"]; x0 = it["x"]
    x1 = min(bg_img.shape[1], x0 + it["w"]); y1 = min(bg_img.shape[0], y0 + it["h"])
    if x1 - x0 < 2 or y1 - y0 < 2:
        continue
    crop = bg_img[y0:y1, x0:x1]
    l = 0.2126 * lin(crop[..., 0]) + 0.7152 * lin(crop[..., 1]) + 0.0722 * lin(crop[..., 2])
    bg = float(np.percentile(l, 92))                       # 无文字图 → 真实背景
    b_rgb = crop.reshape(-1, 3).mean(0)
    a = it["a"]
    fg = (1 - a) * float(L(b_rgb)) + a * float(L([it["r"], it["g"], it["bb"]]))
    cr = (max(fg, bg) + 0.05) / (min(fg, bg) + 0.05)
    need = 3.0 if it["fs"] >= 24 else 4.5
    rec = {**it, "cr": round(cr, 2), "need": need, "bg": round(bg, 3)}
    res.append(rec)
    (fails if cr < need else warns if cr < need + 0.5 else []).append(rec)

print(f"\nFAIL {len(fails)} / WARN {len(warns)} / total {len(res)}")
for f in sorted(fails, key=lambda r: r["cr"])[:30]:
    print(f"p{f['pi']} {f['cr']:.2f}<{f['need']} fs={f['fs']} bg={f['bg']} [{f['txt']}] @({f['x']},{f['y']})")
print("min", round(min(r["cr"] for r in res), 2))

# -*- coding: utf-8 -*-
"""C5 审计：字号清单 + 出界 + 对比度（无文字图取背景）+ 导出 PDF。"""
import collections, json
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8903/pdf/style-c6.html?v=6"
PDF = "D:/健脑/docs/design/pdf/resnap-style-C6.pdf"
SHOT = "D:/健脑/docs/design/pdf/_c6.png"
SHOT2 = "D:/健脑/docs/design/pdf/_c6nt.png"

JS = r"""() => {
  const pages=[...document.querySelectorAll('section.page')];const out=[];const over=[];
  pages.forEach((pg,pi)=>{
    const pr=pg.getBoundingClientRect();
    pg.querySelectorAll('*').forEach(e=>{
      const b=e.getBoundingClientRect();if(!b.width||!b.height)return;
      if(b.right>pr.right+1.2||b.left<pr.left-1.2||b.bottom>pr.bottom+1.2||b.top<pr.top-1.2)
        over.push([pi+1, e.className||e.tagName, Math.round(b.left-pr.left), Math.round(b.top-pr.top),
          Math.round(b.right-pr.left), Math.round(b.bottom-pr.top)]);
    });
    const w=document.createTreeWalker(pg,NodeFilter.SHOW_TEXT);let n;
    while(n=w.nextNode()){const t=(n.textContent||'').trim();if(!t)continue;
      const r=document.createRange();r.selectNodeContents(n);const b=r.getBoundingClientRect();
      if(b.width<3||b.height<3)continue;
      const cs=getComputedStyle(n.parentElement);const c=cs.color.match(/[\d.]+/g).map(Number);
      out.push({pi:pi+1,x:Math.round(b.x),y:Math.round(b.y+window.scrollY),w:Math.round(b.width),
        h:Math.round(b.height),fs:parseFloat(cs.fontSize),r:c[0],g:c[1],bb:c[2],
        a:c.length>3?c[3]:1,txt:t.slice(0,22)});}
  });
  return {out, over, w: document.documentElement.scrollWidth, h: document.body.scrollHeight};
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
    d = p.evaluate(JS)
    p.screenshot(path=SHOT, full_page=True)
    p.pdf(path=PDF, width="1440px", height="1024px", print_background=True,
          margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
    p.add_style_tag(content="*{color:transparent!important;text-shadow:none!important}")
    p.wait_for_timeout(250)
    p.screenshot(path=SHOT2, full_page=True)
    br.close()

items, over = d["out"], d["over"]
json.dump(items, open("D:/健脑/docs/design/pdf/_c6_texts.json", "w", encoding="utf-8"), ensure_ascii=False)
print("doc", d["w"], "x", d["h"], "| text", len(items), "| overflow", len(over))
for o in over[:12]:
    print("  OVER p%d %s [%d,%d,%d,%d]" % (o[0], o[1], o[2], o[3], o[4], o[5]))

by = collections.Counter(i["fs"] for i in items)
print("sizes:", ", ".join(f"{k:g}px×{v}" for k, v in sorted(by.items())))
small = [i for i in items if i["fs"] < 15]
print("under15:", len(small))
for s in small[:15]:
    print("   p%d %gpx [%s]" % (s["pi"], s["fs"], s["txt"]))
for pi in range(1, 9):
    print(f"  p{pi}: {sum(1 for i in items if i['pi']==pi)} 条")

bg_img = np.asarray(Image.open(SHOT2).convert("RGB"), np.float32)
fails, res = [], []
for it in items:
    if it["a"] < 0.15:
        continue
    x0, y0 = it["x"], it["y"]
    x1, y1 = min(bg_img.shape[1], x0 + it["w"]), min(bg_img.shape[0], y0 + it["h"])
    if x1 - x0 < 2 or y1 - y0 < 2:
        continue
    crop = bg_img[y0:y1, x0:x1]
    l = 0.2126 * lin(crop[..., 0]) + 0.7152 * lin(crop[..., 1]) + 0.0722 * lin(crop[..., 2])
    bg = float(np.percentile(l, 92))
    b_rgb = crop.reshape(-1, 3).mean(0)
    a = it["a"]
    fg = (1 - a) * float(L(b_rgb)) + a * float(L([it["r"], it["g"], it["bb"]]))
    cr = (max(fg, bg) + 0.05) / (min(fg, bg) + 0.05)
    need = 3.0 if it["fs"] >= 24 else 4.5
    res.append((cr, it))
    if cr < need:
        fails.append((cr, it))
print(f"\ncontrast: {len(res)} measured, FAIL {len(fails)}, min {min(c for c, _ in res):.2f}")
for cr, it in sorted(fails,key=lambda t:t[0])[:14]:
    print("   p%d %.2f fs=%g [%s]" % (it["pi"], cr, it["fs"], it["txt"]))

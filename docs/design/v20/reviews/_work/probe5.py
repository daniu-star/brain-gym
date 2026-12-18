#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe5: verify the 4 flagged contrast nodes using a bg sampled just OUTSIDE
the text box (avoids glyph-fill false positives for huge display type)."""
import io, json, os
from collections import Counter
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V18 = r"D:/健脑/docs/design/v18/out"

TARGETS = {
    "03-trend": [("v", "+6.4")],
    "11-train": [("no", "Today")],
    "13-nback": [("k", ""), ("cap", "")],
}

def lum(r, g, b):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else pow((v / 255 + 0.055) / 1.055, 2.4)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def ratio(a, b):
    L1, L2 = lum(*a), lum(*b)
    return (max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)

out = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for page, tg in TARGETS.items():
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/" + page + ".html", wait_until="load")
        pg.wait_for_timeout(350)
        items = pg.evaluate("""(tg) => tg.map(([cls, txt]) => {
          const all = Array.from(document.querySelectorAll('.'+cls));
          const el = all.find(e => txt ? (e.innerText||'').includes(txt) : true);
          if(!el) return null;
          const r = el.getBoundingClientRect();
          const cs = getComputedStyle(el);
          const chain = [];
          let p = el;
          for(let i=0;i<4 && p;i++){ const c=getComputedStyle(p);
            chain.push({tag:p.tagName, cls:p.className.toString().slice(0,24),
              bg:c.backgroundColor, bgi:c.backgroundImage.slice(0,40)}); p=p.parentElement; }
          return {rect:[r.left,r.top,r.width,r.height].map(v=>Math.round(v)),
            fg:cs.color, fs:cs.fontSize, chain:chain};
        })""", tg)
        shot = os.path.join(ROOT, "_work", "p5_%s.png" % page)
        pg.screenshot(path=shot)
        im = Image.open(shot).convert("RGB")
        rows = []
        for it in items:
            if not it:
                rows.append(None); continue
            x, y, w, h = it["rect"]
            boxes = {
                "left": (max(0, x - 26), y + 2, max(1, x - 4), min(im.height, y + h - 2)),
                "above": (x + 2, max(0, y - 14), min(im.width, x + w - 2), max(1, y - 3)),
            }
            bgpx = None
            for k, b in boxes.items():
                if b[2] - b[0] < 5 or b[3] - b[1] < 4:
                    continue
                px = list(im.crop(b).get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.crop(b).getdata())
                bgpx = Counter(px).most_common(1)[0][0]
                bgkey = k
                if bgpx:
                    break
            m = it["fg"].replace("rgba", "").replace("rgb", "").strip("() ").split(",")
            fr, fg_, fb = [float(v) for v in m[:3]]
            al = float(m[3]) if len(m) > 3 else 1.0
            eff = (fr * al + bgpx[0] * (1 - al), fg_ * al + bgpx[1] * (1 - al), fb * al + bgpx[2] * (1 - al))
            rows.append({"rect": it["rect"], "fg": it["fg"], "fs": it["fs"], "bgpx": list(bgpx),
                         "bgFrom": bgkey, "ratio": round(ratio(eff, bgpx), 2), "chain": it["chain"]})
        out[page] = rows
        ctx.close()
    br.close()

io.open(os.path.join(ROOT, "_work", "probe5.json"), "w", encoding="utf-8").write(
    json.dumps(out, ensure_ascii=False, indent=1))
for p, rs in out.items():
    for r in rs:
        if r:
            print("%-10s ratio=%.2f fs=%s fg=%s bg=%s(%s) rect=%s" % (p, r["ratio"], r["fs"], r["fg"], r["bgpx"], r["bgFrom"], r["rect"]))
            print("    chain:", json.dumps(r["chain"][:3], ensure_ascii=True)[:280])
        else:
            print(p, "NOT FOUND")

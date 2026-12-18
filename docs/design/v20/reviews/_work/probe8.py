#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe8: ring-sampled background for the 4 v20 contrast suspects, to prove the
text sits on a bright shaft band rather than on a light glyph."""
import io, json, os
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V20 = r"D:/健脑/docs/design/v20/out/02-today.html"

def lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
def L(c): return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])
def R(a, b):
    l1, l2 = L(a), L(b)
    return (max(l1, l2) + .05) / (min(l1, l2) + .05)

SUS = [("/ 100", 13), ("RESNAP", 13), ("W42", 13), ("差值", 13)]

with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--force-color-profile=srgb"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto("file:///" + V20, wait_until="load")
    pg.wait_for_timeout(450)
    shot = os.path.join(ROOT, "_work", "v20_ring.png")
    pg.screenshot(path=shot)
    im = Image.open(shot).convert("RGB")
    for key, fs in SUS:
        info = pg.evaluate("""(key) => {
          for(const el of document.querySelectorAll('body *')){
            let t='';for(const n of el.childNodes)if(n.nodeType===3)t+=n.nodeValue;
            t=t.replace(/\\s+/g,' ').trim();
            if(!t.includes(key))continue;
            if(el.childElementCount>0)continue;
            const q=el.getBoundingClientRect();
            const cs=getComputedStyle(el);
            const under=document.elementFromPoint(q.left-8, q.top+q.height/2);
            return {rect:[q.left,q.top,q.width,q.height].map(v=>Math.round(v)),
              color:cs.color, fs:cs.fontSize, txt:t.slice(0,24),
              under:under? under.className.toString().slice(0,24):null,
              underTag:under? under.tagName:null};
          }
          return null;}""", key)
        if not info:
            print(key, "not found"); continue
        x, y, w, h = info["rect"]
        pts = []
        for dy in (-7, -5, h + 4, h + 6):
            for dx in (max(1, w // 4), max(1, w // 2), max(1, w * 3 // 4)):
                px = (x + dx, y + dy)
                if 0 <= px[0] < 1440 and 0 <= px[1] < 900:
                    pts.append(im.getpixel(px))
        for dx in (-8, -6, w + 5, w + 7):
            for dy in (max(1, h // 3), max(1, h // 2), max(1, h * 2 // 3)):
                px = (x + dx, y + dy)
                if 0 <= px[0] < 1440 and 0 <= px[1] < 900:
                    pts.append(im.getpixel(px))
        pts = [p for p in pts if isinstance(p, tuple)]
        lum = sorted(pts, key=L)
        dark, bright = lum[0], lum[-1]
        m = info["color"].replace("rgba", "").replace("rgb", "").strip("() ").split(",")
        fr, fg_, fb = [float(v) for v in m[:3]]
        al = float(m[3]) if len(m) > 3 else 1.0
        out = {}
        for nm, b in (("on darkest", dark), ("on brightest", bright)):
            eff = (fr * al + b[0] * (1 - al), fg_ * al + b[1] * (1 - al), fb * al + b[2] * (1 - al))
            out[nm] = (round(R(eff, b), 2), b)
        print("%-8s fs=%s rect=%s under=%s/%s" % (key, info["fs"], info["rect"], info["under"], info["underTag"]))
        print("   fg=%s samples=%d dark=%s ratio=%.2f | bright=%s ratio=%.2f" % (
            info["color"], len(pts), out["on darkest"][1], out["on darkest"][0],
            out["on brightest"][1], out["on brightest"][0]))
    ctx.close(); br.close()

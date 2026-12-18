#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe6: measure the live v20 page (dark + glass + grain + vertical type).
Outputs ASCII-safe JSON for the report."""
import io, json, os
from collections import Counter
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V20 = r"D:/健脑/docs/design/v20/out/02-today.html"
OUT = os.path.join(ROOT, "_work", "probe6.json")

def lum(r, g, b):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else pow((v / 255 + 0.055) / 1.055, 2.4)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)

def ratio(a, b):
    L1, L2 = lum(*a), lum(*b)
    return (max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)

JS_TEXT = r"""
() => {
  const out=[];
  for(const el of document.querySelectorAll('body *')){
    let t='';for(const n of el.childNodes)if(n.nodeType===3)t+=n.nodeValue;
    t=t.replace(/\s+/g,' ').trim();
    if(t.length<3||el.childElementCount>0)continue;
    const q=el.getBoundingClientRect();
    if(q.width<24||q.height<10||q.top<0||q.top>=900||q.left>=1440)continue;
    const cs=getComputedStyle(el);
    if(cs.visibility==='hidden'||parseFloat(cs.opacity)<0.2)continue;
    let onGlass=false,p=el.parentElement;
    while(p){if(p.classList&&p.classList.contains('glass')){onGlass=true;break;}p=p.parentElement;}
    out.push({i:out.length,fg:cs.color,fs:parseFloat(cs.fontSize),cls:el.className.toString().slice(0,22),
      rect:[q.left,q.top,q.width,q.height].map(v=>Math.round(v)),
      vert:cs.writingMode, onGlass:onGlass, txt:t.slice(0,26)});
  }
  return out.slice(0,90);
}
"""

res = {"snapshot": "v20/out/02-today.html built 10:46"}
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--force-color-profile=srgb"])
    ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:80]))
    pg.goto("file:///" + V20, wait_until="load")
    pg.wait_for_timeout(500)
    res["jsErrors"] = errs
    res["title"] = pg.title()
    res["docH"] = pg.evaluate("() => document.documentElement.scrollHeight")
    res["canvas"] = pg.evaluate("""() => {const s=document.querySelector('.screen');
      return s? [s.offsetWidth,s.offsetHeight] : null;}""")
    res["layers"] = pg.evaluate("""() => ['plate','shaft','haze','glass','grain'].map(c=>{
      const e=document.querySelector('.'+c);
      return e? {c:c, z:getComputedStyle(e).zIndex, op:getComputedStyle(e).opacity,
                 blend:getComputedStyle(e).mixBlendMode} : {c:c,none:1};
    })""")
    res["clipped"] = pg.evaluate("""() => {
      const bad=[];for(const el of document.querySelectorAll('body *')){
        const q=el.getBoundingClientRect();
        if(q.height<8)continue;
        if(q.bottom>901.5||q.right>1441.5){bad.push({cls:el.className.toString().slice(0,20),
          b:Math.round(q.bottom),r:Math.round(q.right),t:Math.round(q.top)});}
      }
      return bad.slice(0,8);}""")
    tabs = pg.evaluate("""() => {
      const out=[];const seen=new Set();
      for(let i=0;i<40;i++){
        const ev=new KeyboardEvent('keydown',{key:'Tab'});
        document.dispatchEvent(ev);
        // playwright actually moves focus via real Tab below; placeholder
      }
      return out;
    }""")
    cands = pg.evaluate(JS_TEXT)
    shot_on = os.path.join(ROOT, "_work", "v20_on.png")
    pg.screenshot(path=shot_on)
    im_on = Image.open(shot_on).convert("RGB")

    # grain off render
    pg.evaluate("() => { const g=document.querySelector('.grain'); if(g) g.style.display='none'; }")
    pg.wait_for_timeout(80)
    shot_off = os.path.join(ROOT, "_work", "v20_off.png")
    pg.screenshot(path=shot_off)
    im_off = Image.open(shot_off).convert("RGB")
    pg.evaluate("() => { const g=document.querySelector('.grain'); if(g) g.style.display=''; }")

    rows = []
    for c in cands:
        x, y, w, h = c["rect"]
        # bg sample just left of the text box, inside its own block
        b = (max(0, x - 20), y + 2, max(1, x - 5), min(im_on.height, y + h - 2))
        if b[2] - b[0] < 4:
            b = (x + 2, max(0, y - 12), min(im_on.width, x + w - 2), max(1, y - 3))
        def modal(im):
            crop = im.crop(b)
            px = list(crop.getdata())
            if not px:
                return None
            return Counter(px).most_common(1)[0][0]
        bg_on, bg_off = modal(im_on), modal(im_off)
        if not bg_on or not bg_off:
            continue
        m = c["fg"].replace("rgba", "").replace("rgb", "").strip("() ").split(",")
        fr, fg_, fb = [float(v) for v in m[:3]]
        al = float(m[3]) if len(m) > 3 else 1.0
        eff = (fr * al + bg_on[0] * (1 - al), fg_ * al + bg_on[1] * (1 - al), fb * al + bg_on[2] * (1 - al))
        need = 3.0 if c["fs"] >= 24 else 4.5
        rows.append({"txt": c["txt"], "cls": c["cls"], "fs": c["fs"], "fg": c["fg"],
                     "bg": list(bg_on), "bgNoGrain": list(bg_off),
                     "ratio": round(ratio(eff, bg_on), 2), "need": need,
                     "vert": c["vert"], "onGlass": c["onGlass"], "rect": c["rect"]})
    rows.sort(key=lambda r: r["ratio"])
    res["texts"] = {"count": len(rows), "fail": len([r for r in rows if r["ratio"] < r["need"]]),
                    "worst": rows[:8], "best": rows[-3:]}
    # grain amplitude in a clean patch (no text): use top-left 200x120 area
    def rowof(im, box):
        crop = im.crop(box).convert("L")
        px = list(crop.getdata())
        return (round(sum(px) / len(px), 1), round((sum((p - sum(px) / len(px)) ** 2 for p in px) / len(px)) ** 0.5, 1))
    res["grain"] = {"patch(1200,120,200,120)": {"on": rowof(im_on, (1200, 120, 1400, 240)),
                                                "off": rowof(im_off, (1200, 120, 1400, 240))}}
    print("v20 texts=%d fail=%d" % (len(rows), res["texts"]["fail"]))
    for r in rows[:6]:
        print("  ratio=%.2f need=%s fs=%s glass=%s vert=%s bg=%s noGrain=%s %s" % (
            r["ratio"], r["need"], r["fs"], r["onGlass"], r["vert"] != "horizontal-tb",
            r["bg"], r["bgNoGrain"], json.dumps(r["txt"], ensure_ascii=True)[:60]))
    print("grain patch luma/std:", json.dumps(res["grain"]))
    print("clipped:", json.dumps(res["clipped"], ensure_ascii=True)[:300])
    print("docH:", res["docH"], "canvas:", res["canvas"], "errs:", res["jsErrors"])
    print("layers:", json.dumps(res["layers"], ensure_ascii=True)[:400])
    ctx.close()
    br.close()
io.open(OUT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
print("wrote")

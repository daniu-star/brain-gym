#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe3: true rendered contrast via pixel modal colour; dropdown slow-path;
magnet displacement; tilt angle; host-hint usage."""
import io, json, os
from collections import Counter
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V18 = r"D:/健脑/docs/design/v18/out"
OUT = os.path.join(ROOT, "_work", "probe3.json")
PAGES = ["00-cover", "01-landing", "02-today", "03-trend", "04-evidence", "05-ai",
         "07-mobile", "08-switch", "11-train", "12-flanker", "13-nback", "14-settle", "15-effects"]

JS_CANDS = r"""
() => {
  function parse(c){const m=c.match(/rgba?\(([^)]+)\)/);if(!m)return null;
    const p=m[1].split(',').map(x=>parseFloat(x));return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1};}
  const out=[];
  for(const el of document.querySelectorAll('body *')){
    if(el.closest('[aria-hidden="true"]'))continue;
    let txt='';for(const n of el.childNodes){if(n.nodeType===3)txt+=n.nodeValue;}
    txt=txt.replace(/\s+/g,'').trim();
    if(txt.length<4)continue;
    if(el.childElementCount>0)continue;
    const q=el.getBoundingClientRect();
    if(q.width<20||q.height<12||q.width>760||q.height>200)continue;
    if(q.bottom<=0||q.top>=innerHeight||q.right<=0||q.left>=innerWidth)continue;
    const cs=getComputedStyle(el);
    if(cs.visibility==='hidden'||parseFloat(cs.opacity)<=0.05)continue;
    const fg=parse(cs.color);if(!fg)continue;
    out.push({i:out.length,fg:cs.color,a:fg.a,fs:parseFloat(cs.fontSize),
      rect:[q.left,q.top,q.width,q.height].map(v=>Math.round(v)),txt:txt.slice(0,22),
      cls:el.className.toString().slice(0,26),tag:el.tagName});
  }
  return out.slice(0,120);
}
"""


def lum(r, g, b):
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else pow((v / 255 + 0.055) / 1.055, 2.4)
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(c1, c2):
    L1, L2 = lum(*c1), lum(*c2)
    return (max(L1, L2) + 0.05) / (min(L1, L2) + 0.05)


def run():
    res = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--force-color-profile=srgb"])
        for name in PAGES:
            w, h = (390, 844) if name == "07-mobile" else (1440, 900)
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto("file:///" + V18 + "/" + name + ".html", wait_until="load")
            pg.wait_for_timeout(420)
            cands = pg.evaluate(JS_CANDS)
            shot = os.path.join(ROOT, "_work", "bg_%s.png" % name)
            pg.screenshot(path=shot)
            im = Image.open(shot).convert("RGB")
            rows = []
            for c in cands:
                x, y, ww, hh = c["rect"]
                box = (max(0, x + 1), max(0, y + 1), min(im.width, x + ww - 1), min(im.height, y + hh - 1))
                if box[2] - box[0] < 4 or box[3] - box[1] < 4:
                    continue
                crop = im.crop(box)
                px = list(crop.getdata())
                modal, n = Counter(px).most_common(1)[0]
                share = n / float(len(px))
                if share < 0.30:
                    continue
                fg = c["fg"]
                m = fg.replace("rgba", "").replace("rgb", "").strip("() ").split(",")
                fr, fg_, fb = [float(v) for v in m[:3]]
                a = float(m[3]) if len(m) > 3 else 1.0
                eff = (fr * a + modal[0] * (1 - a), fg_ * a + modal[1] * (1 - a), fb * a + modal[2] * (1 - a))
                need = 3 if (c["fs"] >= 24 or (c["fs"] >= 18.66)) else 4.5
                r = ratio(eff, modal)
                if r < need:
                    rows.append({"txt": c["txt"], "cls": c["cls"], "fs": c["fs"], "fg": fg,
                                 "bgpx": list(modal), "share": round(share, 2),
                                 "ratio": round(r, 2), "need": need, "rect": c["rect"]})
            rows.sort(key=lambda r: r["ratio"])
            res[name] = {"cands": len(cands), "trueFails": len(rows), "worst": rows[:6]}
            print("pixcontrast %-12s cands=%d fail=%d worst=%.2f %s" % (
                name, len(cands), len(rows), rows[0]["ratio"] if rows else 0,
                (rows[0]["txt"][:14].encode("ascii", "replace").decode()) if rows else ""))
            ctx.close()

        # ---------- dropdown slow path ----------
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/02-today.html", wait_until="load")
        pg.wait_for_timeout(450)
        trig = pg.query_selector("[data-menu]")
        tb = trig.bounding_box()
        panel = pg.query_selector(".dropdown")
        pb = panel.bounding_box()
        tx, ty = tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2
        gx, gy = pb["x"] + pb["width"] / 2, pb["y"] + pb["height"] / 2
        pg.mouse.move(tx, ty)
        pg.wait_for_timeout(180)
        dd = {"open": pg.evaluate("() => document.querySelector('.dropdown').classList.contains('open')")}
        # slow diagonal crossing: 460 ms total (a slow hand / tremor), 46 steps
        steps = 46
        for i in range(1, steps + 1):
            pg.mouse.move(tx + (gx - tx) * i / steps, ty + (gy - ty) * i / steps)
            pg.wait_for_timeout(10)
        dd["slowPathStillOpen"] = pg.evaluate("() => document.querySelector('.dropdown').classList.contains('open')")
        dd["slowPathOpacity"] = pg.evaluate("() => getComputedStyle(document.querySelector('.dropdown')).opacity")
        pg.mouse.move(tx, ty)
        pg.wait_for_timeout(200)
        # medium: 220 ms
        for i in range(1, 23):
            pg.mouse.move(tx + (gx - tx) * i / 22.0, ty + (gy - ty) * i / 22.0)
            pg.wait_for_timeout(10)
        dd["medPathStillOpen"] = pg.evaluate("() => document.querySelector('.dropdown').classList.contains('open')")
        # re-enter cancel: leave then come back within 150 ms
        pg.mouse.move(tx, ty)
        pg.wait_for_timeout(150)
        pg.mouse.move(400, 600)
        pg.wait_for_timeout(120)
        pg.mouse.move(tx, ty)
        pg.wait_for_timeout(160)
        dd["reenterCancels"] = pg.evaluate("() => document.querySelector('.dropdown').classList.contains('open')")
        dd["gapPx"] = round(((pb["x"] - (tb["x"] + tb["width"])) ** 2 + (pb["y"] - (tb["y"] + tb["height"])) ** 2) ** 0.5, 1)
        dd["trigger"] = [round(v) for v in (tb["x"], tb["y"], tb["width"], tb["height"])]
        dd["panel"] = [round(v) for v in (pb["x"], pb["y"], pb["width"], pb["height"])]
        res["_dropdown"] = dd
        print("dropdown", json.dumps(dd, ensure_ascii=False))

        # ---------- magnet displacement ----------
        mag = pg.evaluate("""() => {
          const it=document.querySelector('.magnet');
          const r=it.getBoundingClientRect();
          return {rect:[r.left,r.top,r.width,r.height].map(v=>Math.round(v))};
        }""")
        x, y, mw, mh = mag["rect"]
        pg.mouse.move(x + mw + 30, y + mh / 2)
        pg.wait_for_timeout(120)
        mag["near"] = pg.evaluate("""() => {
          const it=document.querySelector('.magnet');
          const inner=it.querySelector('.magnet-inner');
          const r=it.getBoundingClientRect();
          return {innerTf:getComputedStyle(inner).transform, hit:[r.left,r.top,r.width,r.height].map(v=>Math.round(v)),
                  pulling:it.classList.contains('is-pulling')};
        }""")
        pg.mouse.move(x + mw / 2, y + mh / 2)
        pg.wait_for_timeout(120)
        mag["inside"] = pg.evaluate("""() => {
          const it=document.querySelector('.magnet');
          const inner=it.querySelector('.magnet-inner');
          const r=it.getBoundingClientRect();
          return {innerTf:getComputedStyle(inner).transform, hit:[r.left,r.top,r.width,r.height].map(v=>Math.round(v))};
        }""")
        res["_magnet"] = mag
        print("magnet", json.dumps(mag, ensure_ascii=False)[:300])
        ctx.close()

        # ---------- tilt angle on 11-train ----------
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/11-train.html", wait_until="load")
        pg.wait_for_timeout(420)
        tilts = pg.evaluate("""() => Array.from(document.querySelectorAll('.tilt')).map(t=>{
          const r=t.getBoundingClientRect();
          return {rect:[r.left,r.top,r.width,r.height].map(v=>Math.round(v)),
                  txt:(t.innerText||'').replace(/\\s+/g,' ').slice(0,60),
                  fs:Array.from(t.querySelectorAll('*')).slice(0,3).map(e=>getComputedStyle(e).fontSize)};
        })""")
        angles = []
        for i in range(len(tilts)):
            r = tilts[i]["rect"]
            pg.mouse.move(r[0] + 4, r[1] + 4)
            pg.wait_for_timeout(60)
            m = pg.evaluate("""(i) => {
              const t=document.querySelectorAll('.tilt')[i];
              return getComputedStyle(t).transform;
            }""", i)
            angles.append({"i": i, "tf": m, "rect": r, "txt": tilts[i]["txt"]})
        pg.mouse.move(5, 895)
        pg.wait_for_timeout(120)
        res["_tilt"] = {"count": len(tilts), "items": angles}
        print("tilt", json.dumps(angles, ensure_ascii=False)[:500])
        ctx.close()

        # ---------- host-hint / hover-reveal usage ----------
        hint = {}
        for name in ("02-today", "11-train", "01-landing"):
            ctx = br.new_context(viewport={"width": 1440, "height": 900})
            pg = ctx.new_page()
            pg.goto("file:///" + V18 + "/" + name + ".html", wait_until="load")
            pg.wait_for_timeout(350)
            hint[name] = pg.evaluate("""() => {
              const h=document.querySelectorAll('.host-hint');
              const v=document.querySelectorAll('.hover-hint');
              return {hostHint:h.length, hoverHint:v.length,
                texts:Array.from(h).map(e=>(e.innerText||'').replace(/\\s+/g,' ').slice(0,18)).slice(0,6),
                tabbable:Array.from(h).filter(e=>e.tabIndex>=0).length};
            }""")
            ctx.close()
        res["_hint"] = hint
        print("hint", json.dumps(hint, ensure_ascii=False)[:300])
        br.close()
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    run()

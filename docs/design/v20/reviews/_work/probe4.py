#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import io, json, os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V18 = r"D:/健脑/docs/design/v18/out"
OUT = os.path.join(ROOT, "_work", "probe4.json")
PAGES = ["00-cover", "01-landing", "02-today", "03-trend", "04-evidence", "05-ai",
         "07-mobile", "08-switch", "11-train", "12-flanker", "13-nback", "14-settle", "15-effects"]

JS = r"""
() => {
  const nodes=[];
  for(const el of document.querySelectorAll('body *')){
    let t='';for(const n of el.childNodes)if(n.nodeType===3)t+=n.nodeValue;
    t=t.replace(/\s+/g,' ').trim();
    if(t.length<3||el.childElementCount>3)continue;
    const q=el.getBoundingClientRect();
    if(q.width<30||q.top>=innerHeight||q.bottom<=0)continue;
    const fs=parseFloat(getComputedStyle(el).fontSize);
    nodes.push({fs:fs,t:t.slice(0,40),n:t.replace(/\s+/g,'').length,cls:el.className.toString().slice(0,20)});
  }
  nodes.sort((a,b)=>b.fs-a.fs);
  const uniq=[];for(const n of nodes){if(!uniq.some(u=>u.t===n.t))uniq.push(n);}
  return {docH:document.documentElement.scrollHeight, top:uniq.slice(0,5)};
}
"""

res = []
with sync_playwright() as pw:
    br = pw.chromium.launch()
    for name in PAGES:
        w, h = (390, 844) if name == "07-mobile" else (1440, 900)
        ctx = br.new_context(viewport={"width": w, "height": h})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/" + name + ".html", wait_until="load")
        pg.wait_for_timeout(300)
        r = pg.evaluate(JS)
        r["page"] = name
        r["names"] = pg.evaluate("() => document.querySelectorAll('[data-name]').length")
        r["spots"] = pg.evaluate("() => document.querySelectorAll('[data-spot]').length")
        r["reveals"] = pg.evaluate("() => document.querySelectorAll('[data-reveal]').length")
        r["notRevealed"] = pg.evaluate("""() => Array.from(document.querySelectorAll('[data-reveal]'))
            .filter(e=>!e.classList.contains('is-in')).length""")
        res.append(r)
        ctx.close()
    br.close()
io.open(OUT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
print("wrote")

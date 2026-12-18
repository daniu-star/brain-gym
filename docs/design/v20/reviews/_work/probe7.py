#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe7: v20 live page — vertical type inventory, real Tab sequence with ring
capture, anchor/button inventory, focus-ring coverage."""
import io, json, os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V20 = r"D:/健脑/docs/design/v20/out/02-today.html"

RING = """(el) => {
  const cs=getComputedStyle(el);
  const before=getComputedStyle(el,'::before');
  return {outline:cs.outline, ring:cs.outlineWidth!=='0px'&&cs.outlineStyle!=='none',
    shadow:cs.boxShadow.slice(0,60), bg:cs.backgroundColor};
}"""

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    pg.goto("file:///" + V20, wait_until="load")
    pg.wait_for_timeout(450)

    res["vertical"] = pg.evaluate("""() => {
      const out=[];
      for(const el of document.querySelectorAll('body *')){
        const wm=getComputedStyle(el).writingMode;
        if(wm && wm!=='horizontal-tb'){
          const q=el.getBoundingClientRect();
          let t='';for(const n of el.childNodes)if(n.nodeType===3)t+=n.nodeValue;
          out.push({cls:el.className.toString().slice(0,24), wm:wm,
            fs:getComputedStyle(el).fontSize, rect:[q.left,q.top,q.width,q.height].map(v=>Math.round(v)),
            n:t.replace(/\\s+/g,'').length, txt:t.replace(/\\s+/g,' ').slice(0,30)});
        }
      }
      return out;}""")

    res["inventory"] = pg.evaluate("""() => {
      const a=Array.from(document.querySelectorAll('a')).map(e=>({
        cls:e.className.toString().slice(0,26), href:e.getAttribute('href'),
        txt:(e.innerText||'').replace(/\\s+/g,' ').slice(0,16),
        cls2:['btn','nav','dropdown'].some(c=>e.className.toString().includes(c))}));
      const b=Array.from(document.querySelectorAll('button')).map(e=>({
        cls:e.className.toString().slice(0,20), txt:(e.innerText||'').replace(/\\s+/g,' ').slice(0,12)}));
      return {a:a.length, btn:b.length, bareA:a.filter(x=>!x.cls2).length,
        bareList:a.filter(x=>!x.cls2).slice(0,6), btns:b.slice(0,6)};}""")

    tabs = []
    for i in range(1, 15):
        pg.keyboard.press("Tab")
        pg.wait_for_timeout(70)
        tabs.append(pg.evaluate("""(ring) => {
          const el=document.activeElement;
          if(!el||el===document.body||el===document.documentElement)
            return {end:true, tag:el?el.tagName:null};
          const cs=getComputedStyle(el);
          const r=el.getBoundingClientRect();
          return {tag:el.tagName, cls:el.className.toString().slice(0,24),
            txt:(el.innerText||'').replace(/\\s+/g,' ').slice(0,16),
            outline:cs.outline, ring:(cs.outlineWidth!=='0px'&&cs.outlineStyle!=='none'),
            box:cs.boxShadow.slice(0,40),
            rect:[r.left,r.top,r.width,r.height].map(v=>Math.round(v))};
        }""", i))
    res["tabs"] = tabs
    print("vertical:", json.dumps(res["vertical"], ensure_ascii=True)[:400])
    print("inventory:", json.dumps(res["inventory"], ensure_ascii=True)[:400])
    for t in tabs:
        print("  tab", json.dumps(t, ensure_ascii=True)[:170])
    ctx.close()
    br.close()

io.open(os.path.join(ROOT, "_work", "probe7.json"), "w", encoding="utf-8").write(
    json.dumps(res, ensure_ascii=False, indent=1))
print("wrote")

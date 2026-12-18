#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v20 UX probe 2: contrast (leaf text only), state coverage, spotlight alpha,
touch nameplate, dropdown 200ms, magnet hitbox, tilt angle."""
import io, json, os
from playwright.sync_api import sync_playwright
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V18 = r"D:/健脑/docs/design/v18/out"
OUT = os.path.join(ROOT, "_work", "probe2.json")
PAGES = ["00-cover", "01-landing", "02-today", "03-trend", "04-evidence", "05-ai",
         "07-mobile", "08-switch", "11-train", "12-flanker", "13-nback", "14-settle", "15-effects"]

JS_CONTRAST = r"""
() => {
  function lum(r,g,b){const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b);}
  function parse(c){const m=c.match(/rgba?\(([^)]+)\)/);if(!m)return null;
    const p=m[1].split(',').map(x=>parseFloat(x));return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1};}
  function opaqueBg(el){for(let n=el;n&&n.nodeType===1;n=n.parentElement){
      const cs=getComputedStyle(n);const c=parse(cs.backgroundColor);
      if(c&&c.a>=0.92)return c;}return {r:255,g:255,b:255,a:1};}
  // leaf text: element that directly owns a text node of length>=2
  const out={pairs:[],fails:0,checked:0,transparentText:0};
  for(const el of document.querySelectorAll('body *')){
    if(el.closest('[aria-hidden="true"]'))continue;
    let txt='';
    for(const n of el.childNodes){if(n.nodeType===3)txt+=n.nodeValue;}
    txt=txt.replace(/\s+/g,'').trim();
    if(txt.length<2)continue;
    const q=el.getBoundingClientRect();
    if(q.bottom<=0||q.top>=innerHeight||q.right<=0||q.left>=innerWidth)continue;
    const cs=getComputedStyle(el);
    if(cs.visibility==='hidden'||cs.display==='none')continue;
    if(parseFloat(cs.opacity)<=0.05)continue;
    const fg=parse(cs.color);if(!fg)continue;
    if(fg.a<0.95){out.transparentText++;continue;}
    if(/-webkit-text-fill-color/.test('') ){}
    const tfc=cs.webkitTextFillColor;
    if(tfc&&/rgba\(0, 0, 0, 0\)/.test(tfc)){out.transparentText++;continue;}
    const bg=opaqueBg(el);
    const L1=lum(fg.r,fg.g,fg.b),L2=lum(bg.r,bg.g,bg.b);
    const ratio=(Math.max(L1,L2)+0.05)/(Math.min(L1,L2)+0.05);
    const fs=parseFloat(cs.fontSize),bold=parseInt(cs.fontWeight,10)>=700;
    const need=(fs>=24||(fs>=18.66&&bold))?3:4.5;
    out.checked++;
    if(ratio<need)out.fails++;
    out.pairs.push({r:Math.round(ratio*100)/100,need:need,fs:fs,
      fg:'rgb('+[fg.r,fg.g,fg.b].join(',')+')',bg:'rgb('+[bg.r,bg.g,bg.b].join(',')+')',
      txt:txt.slice(0,18)});
  }
  out.pairs.sort((a,b)=>a.r-b.r);
  return {checked:out.checked,fails:out.fails,transparentText:out.transparentText,
          worst:out.pairs.slice(0,4),n:out.pairs.length};
}
"""

JS_STATE = r"""
() => {
  const cls=[];
  for(const el of document.querySelectorAll('body *')){
    const c=(el.className&&el.className.toString)||'';
    if(/\b(state-|is-empty|empty|loading|skeleton|spinner|shimmer|offline|error|denied|retry|first-run|onboard)/i.test(c))
      cls.push(el.tagName.toLowerCase()+'.'+c.toString().slice(0,30));
  }
  const words=['暂无','没有数据','重试','离线','断网','无权限','首次','加载中','稍等','定不可用'];
  const hits=[];
  const t=document.body.innerText||'';
  for(const w of words){const i=t.indexOf(w);if(i>=0)hits.push(w+'@'+i);}
  // 真实组件
  const btnLike=document.querySelectorAll('button,.btn,[role=button]').length;
  return {stateClasses:[...new Set(cls)].slice(0,12),wordHits:hits,btnLike:btnLike,
    ariaLive:document.querySelectorAll('[aria-live],[role=status],[role=alert]').length,
    dialog:document.querySelectorAll('[role=dialog],[aria-modal]').length,
    pressed:document.querySelectorAll('[aria-pressed],[aria-checked],[aria-selected]').length,
    forms:document.querySelectorAll('form,input,select,textarea').length};
}
"""


def run():
    res = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=["--force-color-profile=srgb"])
        # ---------- part 1: contrast + states ----------
        for name in PAGES:
            w, h = (390, 844) if name == "07-mobile" else (1440, 900)
            ctx = br.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto("file:///" + V18 + "/" + name + ".html", wait_until="load")
            pg.wait_for_timeout(500)
            c = pg.evaluate(JS_CONTRAST)
            s = pg.evaluate(JS_STATE)
            res[name] = {"contrast": c, "state": s}
            print("contrast", name, "checked=%d fails=%d worst=%.2f" % (c["checked"], c["fails"], c["worst"][0]["r"] if c["worst"] else 0))
            ctx.close()

        # ---------- part 2: spotlight alpha, measured from pixels ----------
        spot = {}
        for name in ("02-today", "04-evidence", "01-landing"):
            ctx = br.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto("file:///" + V18 + "/" + name + ".html", wait_until="load")
            pg.wait_for_timeout(400)
            # force spotlight on, centred at 20%,20% so a far corner is fully dimmed
            pg.evaluate("""() => {
              const host=document.querySelector('[data-spot]')||document.body;
              let s=document.querySelector('.spotlight');
              if(!s){s=document.createElement('div');s.className='spotlight';
                s.setAttribute('aria-hidden','true');
                s.innerHTML='<div class="dim"></div><div class="warm"></div>';document.body.appendChild(s);}
              s.style.transition='none';
              s.style.transform='translate3d(' + (-720+0.2*1440) + 'px,' + (-450+0.2*900) + 'px,0)';
              s.classList.add('on');
              window.__sp=s;
            }""")
            pg.wait_for_timeout(120)
            # find a blank paper pixel: sample a patch far from center, pick modal colour
            info = pg.evaluate("""() => {
              const s=document.querySelector('.spotlight');
              const dm=document.querySelector('.spotlight .dim');
              return {op:getComputedStyle(s).opacity, tf:getComputedStyle(s).transform,
                      dimBg:getComputedStyle(dm).backgroundImage.slice(0,160)};
            }""")
            shot_on = os.path.join(ROOT, "_work", "spot_%s_on.png" % name)
            pg.screenshot(path=shot_on)
            pg.evaluate("() => { const s=document.querySelector('.spotlight'); s.classList.remove('on'); }")
            pg.wait_for_timeout(60)
            shot_off = os.path.join(ROOT, "_work", "spot_%s_off.png" % name)
            pg.screenshot(path=shot_off)
            ctx.close()

            def patch(p, box):
                im = Image.open(p).convert("RGB").crop(box)
                px = list(im.getdata())
                # modal colour
                from collections import Counter
                return Counter(px).most_common(1)[0]
            # far corner region (dimmed) vs same region undimmed
            BOX = (40, 760, 240, 880)
            on_col, on_n = patch(shot_on, BOX)
            off_col, off_n = patch(shot_off, BOX)
            out = {"info": info, "on": on_col, "onN": on_n, "off": off_col, "offN": off_n,
                   "delta": [off_col[i] - on_col[i] for i in range(3)],
                   "ratio": [round(on_col[i] / off_col[i], 4) if off_col[i] else None for i in range(3)]}
            spot[name] = out
            print("spot %-12s off=%s on=%s d=%s" % (name, off_col, on_col, out["delta"]))
        res["_spotlight"] = spot

        # ---------- part 3: touch / hover ----------
        touch = {}
        ctx = br.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
                             user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148")
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/02-today.html", wait_until="load")
        pg.wait_for_timeout(400)
        touch["hoverMedia"] = pg.evaluate("() => matchMedia('(hover: hover) and (pointer: fine)').matches")
        touch["plateBefore"] = pg.evaluate("() => { const p=document.querySelector('.nameplate'); return p? getComputedStyle(p).opacity : null; }")
        touch["namesVisible"] = pg.evaluate("() => Array.from(document.querySelectorAll('[data-name]')).map(e=>e.getAttribute('data-name'))")
        # tap a nav link that has data-name and href '#'-ish
        el = pg.query_selector('a[data-name][href="#/trend"]')
        if el:
            box = el.bounding_box()
            touch["tapTarget"] = {"name": el.get_attribute("data-name"), "box": box}
            try:
                pg.tap('a[data-name][href="#/trend"]')
            except Exception as e:
                touch["tapErr"] = str(e)[:100]
            pg.wait_for_timeout(60)
            touch["plateAfterTap60ms"] = pg.evaluate("() => { const p=document.querySelector('.nameplate'); return p? {op:getComputedStyle(p).opacity, txt:p.textContent, cls:p.className} : null; }")
            pg.wait_for_timeout(500)
            touch["plateAfterTap560ms"] = pg.evaluate("() => { const p=document.querySelector('.nameplate'); return p? {op:getComputedStyle(p).opacity, txt:p.textContent} : null; }")
        touch["afterTapURL"] = pg.url
        touch["spotInstalled"] = pg.evaluate("() => !!document.querySelector('.spotlight')")
        touch["tiltInstalled"] = pg.evaluate("() => !!document.querySelector('.tilt')")
        ctx.close()
        res["_touch"] = touch
        print("touch hoverMedia=%s plateBefore=%s spot=%s" % (touch["hoverMedia"], touch["plateBefore"], touch["spotInstalled"]))

        # ---------- part 4: dropdown timing + magnet + tilt ----------
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/02-today.html", wait_until="load")
        pg.wait_for_timeout(500)
        trig = pg.query_selector("[data-menu]")
        tb = trig.bounding_box()
        pg.mouse.move(tb["x"] + tb["width"] / 2, tb["y"] + tb["height"] / 2)
        pg.wait_for_timeout(60)
        dd = {}
        dd["openAfterEnter"] = pg.evaluate("() => { const d=document.querySelector('.dropdown'); return {vis:getComputedStyle(d).visibility, op:getComputedStyle(d).opacity, cls:d.className}; }")
        # move out and sample at 100/200/260 ms
        pg.mouse.move(200, 500)
        t0 = pg.evaluate("() => performance.now()")
        samples = []
        for wait in (80, 120, 80, 60):
            pg.wait_for_timeout(wait)
            samples.append(pg.evaluate("() => { const d=document.querySelector('.dropdown'); const cs=getComputedStyle(d); return {t:Math.round(performance.now()), vis:cs.visibility, op:Math.round(parseFloat(cs.opacity)*100)/100}; }"))
        dd["closeSamples"] = samples
        dd["everReopened"] = pg.evaluate("() => document.querySelector('.dropdown').classList.contains('open')")
        res["_dropdown"] = dd
        print("dropdown", json.dumps(dd, ensure_ascii=False)[:260])

        # magnet: hitbox stability + max displacement
        mag = pg.evaluate("""async () => {
          const it=document.querySelector('.magnet'); if(!it) return null;
          const inner=it.querySelector('.magnet-inner')||it.firstElementChild;
          const r0=it.getBoundingClientRect();
          const hit0=[r0.left,r0.top,r0.width,r0.height].map(v=>Math.round(v));
          return {hit0:hit0, innerCls:inner?inner.className:null, hasInner:!!it.querySelector('.magnet-inner')};
        }""")
        res["_magnet"] = mag
        print("magnet", json.dumps(mag, ensure_ascii=False)[:200])

        tilt = pg.evaluate("""() => {
          const t=document.querySelector('.tilt'); if(!t) return null;
          const r=t.getBoundingClientRect();
          return {rect:[r.left,r.top,r.width,r.height].map(v=>Math.round(v)),
                  txt:(t.innerText||'').replace(/\\s+/g,' ').slice(0,40),
                  cards:document.querySelectorAll('.tilt').length};
        }""")
        res["_tilt"] = tilt
        print("tilt", json.dumps(tilt, ensure_ascii=False)[:200])
        ctx.close()

        # ---------- part 5: 11-train magnet/tilt usage ----------
        ctx = br.new_context(viewport={"width": 1440, "height": 900})
        pg = ctx.new_page()
        pg.goto("file:///" + V18 + "/11-train.html", wait_until="load")
        pg.wait_for_timeout(400)
        res["_train"] = pg.evaluate("""() => ({
          magnets:document.querySelectorAll('.magnet').length,
          tilts:document.querySelectorAll('.tilt').length,
          magnetTexts:Array.from(document.querySelectorAll('.magnet')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').slice(0,14)),
          tiltTexts:Array.from(document.querySelectorAll('.tilt')).map(e=>(e.innerText||'').replace(/\\s+/g,' ').slice(0,14))
        })""")
        print("train", json.dumps(res["_train"], ensure_ascii=False)[:300])
        ctx.close()
        br.close()

    io.open(OUT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    run()

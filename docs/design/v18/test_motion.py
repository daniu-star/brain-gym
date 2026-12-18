# -*- coding: utf-8 -*-
"""六个效果 + 光标：逐条实测（不靠肉眼）"""
import os, io, json
from playwright.sync_api import sync_playwright

OUT = os.path.abspath('out')
def url(f): return 'file:///' + os.path.join(OUT, f).replace('\\', '/')

res = {}
with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={'width': 1440, 'height': 900})

    # 1 名称牌
    pg.goto(url('02-today.html')); pg.wait_for_timeout(350)
    pg.hover('nav.nav a:nth-child(2)'); pg.wait_for_timeout(250)
    res['nameplate'] = pg.evaluate("""()=>{const n=document.querySelector('.nameplate');
      if(!n) return 'no node';
      const cs=getComputedStyle(n);
      return {text:n.textContent, show:n.classList.contains('show'), opacity:cs.opacity};}""")

    # 2 下拉：离开后 200ms 才收
    pg.goto(url('02-today.html')); pg.wait_for_timeout(300)
    pg.hover('[data-menu]'); pg.wait_for_timeout(200)
    open1 = pg.evaluate("()=>document.getElementById('m-more').classList.contains('open')")
    pg.mouse.move(30, 780); pg.wait_for_timeout(120)
    mid = pg.evaluate("()=>document.getElementById('m-more').classList.contains('open')")
    pg.wait_for_timeout(200)
    end = pg.evaluate("()=>document.getElementById('m-more').classList.contains('open')")
    res['dropdown'] = {'open_on_hover': open1, 'still_open_120ms': mid, 'closed_320ms': not end}

    # 3 倾斜
    pg.goto(url('11-train.html')); pg.wait_for_timeout(300)
    box = pg.eval_on_selector('.tilt.card', "e=>{const r=e.getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2];}")
    pg.mouse.move(box[0]-60, box[1]-40); pg.wait_for_timeout(120)
    res['tilt'] = pg.eval_on_selector('.tilt.card', "e=>({t:getComputedStyle(e).transform.slice(0,40), cls:e.className.includes('is-tilting')})")
    pg.mouse.move(5, 880); pg.wait_for_timeout(300)
    res['tilt_reset'] = pg.eval_on_selector('.tilt.card', "e=>getComputedStyle(e).transform")

    # 4 磁吸（内容层位移，命中框不动）
    pg.goto(url('01-landing.html')); pg.wait_for_timeout(300)
    b = pg.eval_on_selector('.magnet', "e=>{const r=e.getBoundingClientRect();return [r.left+r.width/2, r.top+r.height/2];}")
    hit_before = pg.eval_on_selector('.magnet', "e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y)];}")
    pg.mouse.move(b[0]-30, b[1]-8); pg.wait_for_timeout(120)
    inner = pg.eval_on_selector('.magnet .magnet-inner', "e=>getComputedStyle(e).transform")
    hit_after = pg.eval_on_selector('.magnet', "e=>{const r=e.getBoundingClientRect();return [Math.round(r.x),Math.round(r.y)];}")
    res['magnet'] = {'inner_moved': inner != 'none', 'hit_box_unchanged': hit_before == hit_after}

    # 5 聚光灯
    pg.goto(url('05-ai.html')); pg.wait_for_timeout(300)
    pg.mouse.move(720, 300); pg.wait_for_timeout(300)
    res['spotlight'] = pg.evaluate("""()=>{const s=document.querySelector('.spotlight');
      return s?{on:s.classList.contains('on'), op:getComputedStyle(s).opacity}:'no node';}""")

    # 6 滚动渐显
    pg.goto(url('01-landing.html')); pg.wait_for_timeout(400)
    res['reveal_first'] = pg.evaluate("()=>{const e=document.querySelector('[data-reveal]');return e?{in:e.classList.contains('is-in'),op:getComputedStyle(e).opacity}:'none';}")
    pg.evaluate("window.scrollTo(0, 2200)"); pg.wait_for_timeout(900)
    res['reveal_scrolled'] = pg.evaluate("()=>{const a=[...document.querySelectorAll('[data-reveal]')];return a.filter(e=>e.classList.contains('is-in')).length+'/'+a.length;}")

    # 7 光标角标（CSS 指向痕迹）
    res['cursor_css'] = pg.evaluate("()=>{const c=document.querySelector('.crop');if(!c)return 'none';const cs=getComputedStyle(c);return {border:cs.borderTopWidth, color:cs.borderTopColor};}")

    # 8 reduced-motion 降级
    pg2 = br.new_page(viewport={'width':1440,'height':900}, reduced_motion='reduce')
    pg2.goto(url('01-landing.html')); pg2.wait_for_timeout(400)
    res['reduced_motion'] = pg2.evaluate("""()=>{const e=document.querySelector('[data-reveal]');
      return {op:getComputedStyle(e).opacity, spot:!!document.querySelector('.spotlight')};}""")
    br.close()

print(json.dumps(res, ensure_ascii=False, indent=1))
io.open('audit/motion.json','w',encoding='utf-8').write(json.dumps(res,ensure_ascii=False,indent=1))

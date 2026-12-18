# -*- coding: utf-8 -*-
import io, json, glob, os, sys
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const out = {page: document.body.getBoundingClientRect().height, clips: [], seams: [], blocks: [], imgs: []};
  const all = [...document.querySelectorAll('body *')];
  const vis = e => {const r=e.getBoundingClientRect(); const s=getComputedStyle(e);
    return r.width>1 && r.height>1 && s.display!=='none' && s.visibility!=='hidden' && parseFloat(s.opacity)>0.05;};
  // 1) 截断检测：文本被裁 / 元素被裁
  for (const e of all) {
    if (!vis(e)) continue;
    const s = getComputedStyle(e);
    const kind = e.tagName.toLowerCase();
    if (e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2) {
      const t = (e.textContent||'').trim().replace(/\s+/g,' ');
      if (t.length || e.scrollHeight > e.clientHeight + 2) {
        out.clips.push({tag:kind, cls:e.className&&e.className.toString().slice(0,40),
          text:t.slice(0,42), sw:e.scrollWidth, cw:e.clientWidth, sh:e.scrollHeight, ch:e.clientHeight,
          ov:s.overflow, ox:s.overflowX, oy:s.overflowY,
          x:Math.round(e.getBoundingClientRect().left), y:Math.round(e.getBoundingClientRect().top)});
      }
    }
  }
  // 2) 顶层结构：找出页面直接子块（父级为 body 的带 class 容器，或其内部第一层 grid/flex）
  const roots = [...document.querySelectorAll('body > *')].filter(vis);
  for (const r of roots) {
    const s = getComputedStyle(r);
    const kids = [...r.children].filter(vis).map(k => {const b=k.getBoundingClientRect();
      return {cls:(k.className||'').toString().slice(0,26), x:Math.round(b.left), w:Math.round(b.width),
              y:Math.round(b.top), h:Math.round(b.height)};});
    out.blocks.push({cls:(r.className||'').toString().slice(0,30), disp:s.display, dir:s.flexDirection,
      gtc:s.gridTemplateColumns, box:[Math.round(r.getBoundingClientRect().width), Math.round(r.getBoundingClientRect().height)],
      kids:kids});
  }
  // 3) 图片：可见区域比例、是否被父级裁切、object-position
  for (const e of all.filter(x=>x.tagName==='IMG'||getComputedStyle(x).backgroundImage!=='none')) {
    if (!vis(e)) continue;
    const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
    let par = e.parentElement, clip = null;
    while (par) {const ps=getComputedStyle(par);
      if (ps.overflow!=='visible'){const pr=par.getBoundingClientRect();
        if (r.left<pr.left-1||r.right>pr.right+1||r.top<pr.top-1||r.bottom>pr.bottom+1){
          clip={pcls:(par.className||'').toString().slice(0,26),
                cutL:Math.round(Math.max(0,pr.left-r.left)), cutR:Math.round(Math.max(0,r.right-pr.right)),
                cutT:Math.round(Math.max(0,pr.top-r.top)), cutB:Math.round(Math.max(0,r.bottom-pr.bottom))};}
        break;}
      par=par.parentElement;}
    out.imgs.push({tag:e.tagName.toLowerCase(), cls:(e.className||'').toString().slice(0,26),
      box:[Math.round(r.width),Math.round(r.height)], op:s.objectPosition, fit:s.objectFit,
      bg:s.backgroundSize, clip:clip});
  }
  return out;
}
"""
rows=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(450)
        d=pg.evaluate(JS); d['file']=os.path.basename(f)
        rows.append(d); pg.close()
    b.close()
io.open('audit/layout.json','w',encoding='utf-8').write(json.dumps(rows,ensure_ascii=False,indent=1))
print('pages', len(rows), 'clips', sum(len(r['clips']) for r in rows), 'imgs', sum(len(r['imgs']) for r in rows))

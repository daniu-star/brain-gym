# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const vis=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const skip=/paper-grain|paper-tex|paper-light|grad-mesh|light-main|light-return|deep-grain|vignette/;
  const plates=[...document.querySelectorAll('body *')].filter(e=>{
    if(!vis(e)) return false; const s=getComputedStyle(e);
    const c=(e.className||'').toString();
    return (e.tagName==='IMG'||/plate|window|arena|panel|side|hero|deep/.test(c)) && 
           (s.backgroundImage!=='none'||e.tagName==='IMG');});
  const res=[];
  for(const pl of plates){
    const pr=pl.getBoundingClientRect();
    const pc=(pl.className||'').toString().slice(0,22);
    for(const e of document.querySelectorAll('body *')){
      if(!vis(e)||e===pl||pl.contains(e)===false&&false) continue;
      const isLeaf=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
      if(!isLeaf) continue;
      const c=(e.className||'').toString(); if(skip.test(c)) continue;
      const r=e.getBoundingClientRect();
      const ovx=Math.max(0,Math.min(r.right,pr.right)-Math.max(r.left,pr.left));
      const ovy=Math.max(0,Math.min(r.bottom,pr.bottom)-Math.max(r.top,pr.top));
      if(ovx<=1||ovy<=1) continue;
      const area=r.width*r.height; if(area<=0) continue;
      const frac=ovx*ovy/area;
      // 文字被图片区完全覆盖 或 部分压在图片上
      res.push({plate:pc, leaf:c.slice(0,18), txt:e.textContent.trim().replace(/\s+/g,' ').slice(0,24),
        frac:+(frac*100).toFixed(0), x:Math.round(r.left), y:Math.round(r.top),
        color:getComputedStyle(e).color, inside: pl.contains(e)});
    }
  }
  // 去重（同一文本同一 plate 只留最高覆盖）
  const m={}; for(const r of res){ const k=r.plate+'|'+r.txt; if(!m[k]||m[k].frac<r.frac) m[k]=r; }
  return Object.values(m).sort((a,b)=>b.frac-a.frac);
}
"""
out=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(500)
        d=pg.evaluate(JS); out.append({'file':os.path.basename(f),'hits':d}); pg.close()
    b.close()
io.open('audit/imgtext.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
for d in out:
    sel=[h for h in d['hits'] if h['frac']>=8]
    if not sel: continue
    print('='*70); print(d['file'])
    for h in sel[:12]:
        print('  %3d%%  plate=.%-14s leaf=.%-14s %s  xy=%s,%s %s'%(h['frac'],h['plate'],h['leaf'],h['color'],h['x'],h['y'],
              'INSIDE' if h['inside'] else 'OVER-LAYER'))
        print('        "%s"'%h['txt'])

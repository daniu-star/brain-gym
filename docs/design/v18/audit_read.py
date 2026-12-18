# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright
from PIL import Image
import numpy as np

JS = r"""
() => {
  const vis=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const skip=/paper-grain|paper-tex|paper-light|grad-mesh|light-main|light-return|deep-grain|vignette|tex-glass|tex-cloth|crop/;
  const plates=[...document.querySelectorAll('body *')].filter(e=>{
    if(!vis(e)) return false; const s=getComputedStyle(e); const c=(e.className||'').toString();
    return (e.tagName==='IMG' || s.backgroundImage!=='none') && !skip.test(c);}).map(e=>e.getBoundingClientRect());
  const out=[];
  for(const e of document.querySelectorAll('body *')){
    if(!vis(e)) continue; const c=(e.className||'').toString(); if(skip.test(c)) continue;
    if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())) continue;
    const r=e.getBoundingClientRect(); const s=getComputedStyle(e);
    let over=0;
    for(const p of plates){ const ix=Math.max(0,Math.min(r.right,p.right)-Math.max(r.left,p.left));
      const iy=Math.max(0,Math.min(r.bottom,p.bottom)-Math.max(r.top,p.top));
      if(r.width*r.height>0) over=Math.max(over, ix*iy/(r.width*r.height)); }
    if(over<0.5) continue;
    out.push({txt:e.textContent.trim().replace(/\s+/g,' ').slice(0,24), cls:c.slice(0,16),
      x:Math.round(r.left), y:Math.round(r.top), w:Math.round(r.width), h:Math.round(r.height),
      color:s.color, fs:s.fontSize, over:+(over*100).toFixed(0)});
  }
  return out;
}
"""
def L(v):
    c=[x/255 for x in v]
    c=[x/12.92 if x<=0.03928 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def parse(c):
    n=[int(x) for x in c.replace('rgba(','').replace('rgb(','').replace(')','').split(',')[:3]]
    return n
rep=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(500)
        items=pg.evaluate(JS)
        png='shots/'+os.path.basename(f).replace('.html','.png')
        if not os.path.exists(png): pg.close(); continue
        im=np.asarray(Image.open(png).convert('RGB')).astype(np.float32)
        H,W,_=im.shape
        for it in items:
            x0,y0=it['x'],it['y']; x1,y1=x0+it['w'],y0+it['h']
            # 取文字盒外 6px 环带作为局部底色（避开文字像素）
            pad=8
            ax0,ay0=max(0,x0-pad),max(0,y0-pad); ax1,ay1=min(W,x1+pad),min(H,y1+pad)
            reg=im[ay0:ay1, ax0:ax1]
            mask=np.ones(reg.shape[:2],bool)
            mask[max(0,y0-ay0):max(0,y1-ay0), max(0,x0-ax0):max(0,x1-ax0)]=False
            if mask.sum()<20: continue
            bg=reg[mask]
            lbg=np.percentile(0.2126*bg[:,0]+0.7152*bg[:,1]+0.0722*bg[:,2], [5,50,95])
            lt=L(parse(it['color']))
            # 最差情形：与 p95 或 p5 之一比对（对浅色字取 p5，对深色字取 p95）
            c_dark=(max(lbg[2],lt)+0.05)/(min(lbg[2],lt)+0.05)
            c_light=(max(lbg[0],lt)+0.05)/(min(lbg[0],lt)+0.05)
            worst=min(c_dark,c_light)
            rep.append(dict(file=os.path.basename(f), **it, bg=[int(v) for v in lbg], worst=round(worst,2)))
        pg.close()
    b.close()
io.open('audit/read.json','w',encoding='utf-8').write(json.dumps(rep,ensure_ascii=False,indent=1))
bad=[r for r in rep if r['worst']<3.0]
print('压在图片上的文字 %d 条，其中最差对比 <3.0 的 %d 条'%(len(rep),len(bad)))
for r in sorted(bad,key=lambda r:r['worst'])[:18]:
    print('  %-14s %.2f  %-5s %-18s bg=%s xy=%s,%s "%s"'%(r['file'],r['worst'],r['fs'],r['cls'],r['bg'],r['x'],r['y'],r['txt']))

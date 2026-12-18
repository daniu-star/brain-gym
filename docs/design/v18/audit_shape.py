# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const R={};
  const skip=/paper-tex|paper-light|paper-grain|grad-mesh|light-main|light-return|tex-glass|tex-cloth|vignette|deep-wash|deep-grain|cropable|\.crop/;
  const vis=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const W=document.body.scrollWidth;
  R.W=W; R.H=document.body.scrollHeight;
  // 1) 所有「带 x 坐标的可见元素」的 x 值直方
  const xs={}; const right={};
  for(const e of document.querySelectorAll('body *')){ if(!vis(e)) continue;
    const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const r=e.getBoundingClientRect();
    const k=Math.round(r.left); xs[k]=(xs[k]||0)+1;
    const k2=Math.round(r.right); right[k2]=(right[k2]||0)+1; }
  R.topX = Object.entries(xs).sort((a,b)=>b[1]-a[1]).slice(0,8).map(([k,v])=>[+k,+v]);
  R.topR = Object.entries(right).sort((a,b)=>b[1]-a[1]).slice(0,6).map(([k,v])=>[+k,+v]);
  R.xCount = Object.keys(xs).length; R.rCount=Object.keys(right).length;
  // 2) 全宽元素（>=90% 屏宽）与半宽元素计数
  let full=0, half=0, other=0;
  for(const e of document.querySelectorAll('body *')){ if(!vis(e)) continue;
    const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const s=getComputedStyle(e); if(!/block|flex|grid/.test(s.display)) continue;
    const w=e.getBoundingClientRect().width;
    if(w>=W*0.9) full++; else if(Math.abs(w-W/2)<W*0.08) half++; else other++; }
  R.full=full; R.half=half; R.other=other;
  // 3) 水平分隔线数量（总高 <=2px 且宽 >=200px）
  let rules=[]; for(const e of document.querySelectorAll('body *')){ if(!vis(e)) continue;
    const r=e.getBoundingClientRect(); if(r.height<=2.5 && r.width>=200)
      rules.push([Math.round(r.width),Math.round(r.top),getComputedStyle(e).backgroundColor]); }
  R.rules=rules;
  // 4) 宏观带：body 一级子块（排除装饰层）的 y 序列与间隙
  const bands=[]; for(const e of document.body.children){ if(!vis(e)) continue;
    const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const r=e.getBoundingClientRect();
    if(r.width<W*0.85) continue;
    bands.push({cls:c.slice(0,22), y:Math.round(r.top), h:Math.round(r.height)}); }
  bands.sort((a,b)=>a.y-b.y);
  R.bands=bands;
  const gaps=[]; for(let i=1;i<bands.length;i++){ const g=bands[i].y-(bands[i-1].y+bands[i-1].h); if(bands[i-1].h>0) gaps.push(g); }
  R.gaps=gaps;
  // 5) 内容列：所有文本节点的左右边界范围
  let L=1e9,Rt=-1e9; for(const e of document.querySelectorAll('body *')){ if(!vis(e)) continue;
    if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())) continue;
    const r=e.getBoundingClientRect(); L=Math.min(L,r.left); Rt=Math.max(Rt,r.right); }
  R.textL=Math.round(L); R.textR=Math.round(Rt);
  return R;
}
"""
out=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(450)
        d=pg.evaluate(JS); d['file']=os.path.basename(f); out.append(d); pg.close()
    b.close()
io.open('audit/shape.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
for d in out:
    print('%-15s W=%s H=%-5s xCount=%-3d full=%-3d half=%-2d other=%-3d rules=%-2d textL/R=%s/%s'%(
        d['file'],d['W'],d['H'],d['xCount'],d['full'],d['half'],d['other'],len(d['rules']),d['textL'],d['textR']))
    print('    bands(gap):',' '.join('%s[%d+%d]'%(b['cls'].split()[0] if b['cls'] else '?',b['y'],b['h']) for b in d['bands']))
    print('    gaps:',d['gaps'])

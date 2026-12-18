# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const R={};
  const vis=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const skip=/paper-grain|paper-tex|paper-light|grad-mesh|light-main|light-return|deep-grain|vignette|tex-glass|tex-cloth|crop/;
  // 文本块宽度分布
  const ws={}; const xs={};
  for(const e of document.querySelectorAll('body *')){
    if(!vis(e)) continue; const c=(e.className||'').toString(); if(skip.test(c)) continue;
    if(![...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())) continue;
    const r=e.getBoundingClientRect();
    const w=Math.round(r.width/10)*10, x=Math.round(r.left/10)*10;
    ws[w]=(ws[w]||0)+1; xs[x]=(xs[x]||0)+1;
  }
  R.textW = Object.entries(ws).sort((a,b)=>b[1]-a[1]).slice(0,10).map(([k,v])=>[+k,+v]);
  R.textX = Object.entries(xs).sort((a,b)=>b[1]-a[1]).slice(0,8).map(([k,v])=>[+k,+v]);
  R.textWCount = Object.keys(ws).length;
  // 全宽带（宽>=1200）的 y 序列
  const bands=[];
  for(const e of document.querySelectorAll('body *')){
    if(!vis(e)) continue; const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const s=getComputedStyle(e); if(!/block|flex|grid/.test(s.display)) continue;
    const r=e.getBoundingClientRect();
    if(Math.abs(r.width-1200)<6) bands.push([Math.round(r.top), Math.round(r.height), c.slice(0,16)]);
  }
  R.bands = bands.sort((a,b)=>a[0]-b[0]).slice(0,14);
  // 是否有元素越出 1200 列（120..1320）
  let out=[];
  for(const e of document.querySelectorAll('body *')){
    if(!vis(e)) continue; const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const r=e.getBoundingClientRect();
    if(r.left< -1 || r.right>1441) continue;
    if(r.width>=1430) continue;
    if(r.left<116 || r.right>1324) out.push([c.slice(0,18), Math.round(r.left), Math.round(r.right)]);
  }
  R.offcol = out.slice(0,10); R.offcolN = out.length;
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
io.open('audit/struct2.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
print('%-15s textW种=%-3d 最常见宽度=%s'%('file','n',''))
for d in out:
    print('%-15s W种=%-3d 最常见W=%s'%(d['file'],d['textWCount'],d['textW'][:4]))
    print('         x值 top=%s'%(d['textX'][:4],))
    print('         全宽带=%s'%(' '.join('%d+%d'%(b[0],b[1]) for b in d['bands'])))
    if d['offcol']: print('         越列(%d)=%s'%(d['offcolN'],d['offcol'][:5]))

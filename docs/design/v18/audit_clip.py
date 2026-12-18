# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const R = {hard:[], spill:[], imgs:[]};
  const rect = e => e.getBoundingClientRect();
  const shown = e => {const s=getComputedStyle(e); const r=rect(e);
    return r.width>1&&r.height>1&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.05;};
  // 叶子文本元素：有直接文本子节点
  const leaves = [...document.querySelectorAll('body *')].filter(e=>{
    if(!shown(e)) return false;
    return [...e.childNodes].some(n=>n.nodeType===3 && n.textContent.trim());
  });
  for (const e of leaves) {
    const s = getComputedStyle(e), r = rect(e);
    const dw = e.scrollWidth - e.clientWidth, dh = e.scrollHeight - e.clientHeight;
    const txt = e.textContent.trim().replace(/\s+/g,' ').slice(0,40);
    const hidden = /hidden|clip/.test(s.overflowX+s.overflowY);
    if (hidden && (dw>2||dh>2)) {
      R.hard.push({t:txt, cls:(e.className||'').toString().slice(0,20), dw, dh,
        ov:s.overflowX+'/'+s.overflowY, x:Math.round(r.left), y:Math.round(r.top),
        w:Math.round(r.width), h:Math.round(r.height)});
    }
    // 溢出最近的非 visible 祖先
    let p=e.parentElement, cut=null;
    while(p && p!==document.body){ const ps=getComputedStyle(p);
      if(ps.overflow!=='visible'){ const pr=rect(p);
        const dx = Math.max(0, Math.round(r.right-pr.right)) + Math.max(0, Math.round(pr.left-r.left));
        const dy = Math.max(0, Math.round(r.bottom-pr.bottom)) + Math.max(0, Math.round(pr.top-r.top));
        if(dx>2||dy>2) cut={p:(p.className||'').toString().slice(0,20), dx, dy, pov:ps.overflow};
        break; }
      p=p.parentElement; }
    if (cut) R.spill.push({t:txt, cls:(e.className||'').toString().slice(0,20), cut, x:Math.round(r.left), y:Math.round(r.top)});
  }
  // 图片/背景图：容器AR vs 图AR、裁切比例
  for (const e of [...document.querySelectorAll('body *')]) {
    const s=getComputedStyle(e);
    const isImg = e.tagName==='IMG';
    const hasBg = s.backgroundImage && s.backgroundImage!=='none' && /url\(/.test(s.backgroundImage);
    if(!isImg && !hasBg) continue;
    if(!shown(e)) continue;
    const r=rect(e);
    const nat = isImg ? [e.naturalWidth, e.naturalHeight] : null;
    let cut=null, p=e.parentElement;
    while(p && p!==document.body){ const ps=getComputedStyle(p);
      if(ps.overflow!=='visible'){ const pr=rect(p);
        cut={p:(p.className||'').toString().slice(0,20),
          L:Math.max(0,Math.round(pr.left-r.left)), R2:Math.max(0,Math.round(r.right-pr.right)),
          T:Math.max(0,Math.round(pr.top-r.top)), B:Math.max(0,Math.round(r.bottom-pr.bottom))};
        break; }
      p=p.parentElement; }
    R.imgs.push({tag:e.tagName.toLowerCase(), cls:(e.className||'').toString().slice(0,20),
      w:Math.round(r.width), h:Math.round(r.height), op:s.objectPosition, fit:s.objectFit,
      bgsize:s.backgroundSize, nat:nat, cut:cut,
      src:(isImg? (e.currentSrc||e.src).split('/').slice(-2).join('/') : s.backgroundImage.slice(-46))});
  }
  return R;
}
"""
out=[]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(500)
        d=pg.evaluate(JS); d['file']=os.path.basename(f); d['H']=pg.evaluate("document.body.scrollHeight")
        out.append(d); pg.close()
    b.close()
io.open('audit/clip.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
for d in out:
    print('%-15s H=%-5s hard=%-3d spill=%-3d imgs=%d'%(d['file'],d['H'],len(d['hard']),len(d['spill']),len(d['imgs'])))

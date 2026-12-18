# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const R = {clips:[], straddle:[]};
  const rect = e => e.getBoundingClientRect();
  const shown = e => {const s=getComputedStyle(e); const r=rect(e);
    return r.width>1&&r.height>1&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.05;};
  // A. 容器级裁切：overflow 非 visible 且 scroll 超出，找出被切掉的后代
  for (const e of [...document.querySelectorAll('body *')]) {
    if (!shown(e)) continue;
    const s = getComputedStyle(e);
    if (s.overflow==='visible' && s.overflowX==='visible' && s.overflowY==='visible') continue;
    const dw = e.scrollWidth-e.clientWidth, dh = e.scrollHeight-e.clientHeight;
    if (dw<=2 && dh<=2) continue;
    const pr = rect(e);
    const victims = [];
    for (const c of e.querySelectorAll('*')) {
      if (!shown(c)) continue;
      const r = rect(c);
      const L=Math.max(0,Math.round(pr.left-r.left)), R2=Math.max(0,Math.round(r.right-pr.right));
      const T=Math.max(0,Math.round(pr.top-r.top)), B=Math.max(0,Math.round(r.bottom-pr.bottom));
      if (L+R2+T+B>3) {
        const isLeaf=[...c.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
        victims.push({cls:(c.className||'').toString().slice(0,18), tag:c.tagName.toLowerCase(),
          txt:isLeaf?c.textContent.trim().replace(/\s+/g,' ').slice(0,26):'',
          cut:{L,R:R2,T,B}});
      }
    }
    R.clips.push({cls:(e.className||'').toString().slice(0,26), tag:e.tagName.toLowerCase(),
      box:[Math.round(pr.width),Math.round(pr.height)], scroll:[e.scrollWidth,e.scrollHeight],
      over:[dw,dh], xy:[Math.round(pr.left),Math.round(pr.top)], n:victims.length,
      victims:victims.slice(0,6)});
  }
  // B. 文字横跨明暗交界（压在图片边缘）：用图片矩形判断，统计文字盒与图片边界的相交
  const imgs=[...document.querySelectorAll('body *')].filter(e=>{
    const s=getComputedStyle(e); if(!shown(e)) return false;
    return e.tagName==='IMG' || (s.backgroundImage!=='none'&&/url\(/.test(s.backgroundImage));})
    .map(e=>rect(e));
  for (const e of [...document.querySelectorAll('body *')]) {
    if(!shown(e)) continue;
    const isLeaf=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());
    if(!isLeaf) continue;
    const s=getComputedStyle(e), r=rect(e);
    const col=s.color;
    if (!/^rgb/.test(col)) continue;
    for (const ir of imgs) {
      const ix=Math.max(0,Math.min(r.right,ir.right)-Math.max(r.left,ir.left));
      const iy=Math.max(0,Math.min(r.bottom,ir.bottom)-Math.max(r.top,ir.top));
      const area=r.width*r.height;
      if(area<=0) continue;
      const frac=(ix*iy)/area;
      if(frac>0.06 && frac<0.94){
        R.straddle.push({txt:e.textContent.trim().replace(/\s+/g,' ').slice(0,30),
          cls:(e.className||'').toString().slice(0,18), frac:+(frac*100).toFixed(0),
          color:col, fs:s.fontSize, x:Math.round(r.left), y:Math.round(r.top)});
        break;
      }
    }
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
        pg.wait_for_timeout(400)
        # 先让入场动效全部落定，再量几何（否则 translate3d 的 16px 位移会被误判成「压图」）
        pg.evaluate("()=>document.querySelectorAll('[data-reveal]').forEach(e=>e.classList.add('is-in'))")
        pg.wait_for_timeout(900)
        d=pg.evaluate(JS); d['file']=os.path.basename(f)
        out.append(d); pg.close()
    b.close()
io.open('audit/clip2.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
for d in out:
    print('%-15s CUT=%-2d victimSum=%-3d STRADDLE=%d'%(d['file'],len(d['clips']),sum(c['n'] for c in d['clips']),len(d['straddle'])))

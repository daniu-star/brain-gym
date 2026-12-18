# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const out=[];
  for(const e of document.querySelectorAll('body *')){
    const s=getComputedStyle(e);
    if(!/flex|grid/.test(s.display)) continue;
    const r=e.getBoundingClientRect();
    if(r.height<5) continue;
    // 子块自然高度之和 vs 容器高度
    let sum=0, n=0;
    for(const k of e.children){
      const ks=getComputedStyle(k);
      if(ks.display==='none'||ks.position==='absolute'||ks.position==='fixed') continue;
      const kr=k.getBoundingClientRect();
      if(kr.height<1) continue;
      if(s.flexDirection.startsWith('column')||s.display==='grid'){
        sum+=kr.height+ (parseFloat(ks.marginTop)||0)+(parseFloat(ks.marginBottom)||0);
        n++;
      }
    }
    if(!s.flexDirection.startsWith('column')&&s.display!=='grid') continue;
    const gap=parseFloat(s.rowGap)||0;
    const need=sum+gap*Math.max(0,n-1);
    if(need>r.height+3 && n>0){
      out.push({cls:(e.className||'').toString().slice(0,24), dir:s.flexDirection,
        box:[Math.round(r.width),Math.round(r.height)], need:Math.round(need), over:Math.round(need-r.height),
        kids:[...e.children].filter(k=>{const ks=getComputedStyle(k);
          return ks.display!=='none'&&ks.position!=='absolute'&&k.getBoundingClientRect().height>1;})
          .map(k=>({c:(k.className||'').toString().slice(0,16),h:Math.round(k.getBoundingClientRect().height),
                    sh:Math.round(k.scrollHeight)}))});
    }
  }
  return out;
}
"""
res={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900}, device_scale_factor=1)
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(450)
        res[os.path.basename(f)]=pg.evaluate(JS); pg.close()
    b.close()
io.open('audit/squeeze.json','w',encoding='utf-8').write(json.dumps(res,ensure_ascii=False,indent=1))
for k,v in res.items():
    if not v: continue
    print('='*70); print(k)
    for s in v[:4]:
        print('  .%-22s %s box=%s 需要=%d 超出=%d'%(s['cls'],s['dir'],s['box'],s['need'],s['over']))
        for kid in s['kids'][:8]:
            print('      %-18s h=%-4d scrollH=%-4d %s'%(kid['c'] or '-',kid['h'],kid['sh'],
                  '<-- 被压' if kid['sh']>kid['h']+3 else ''))

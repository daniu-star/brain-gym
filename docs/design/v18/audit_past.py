# -*- coding: utf-8 -*-
"""真·出画：元素墨迹超出画框（会被截图/画布切掉）。"""
import io,json,glob,os
from playwright.sync_api import sync_playwright
JS=r"""
()=>{
 const root=document.querySelector('.screen')||document.querySelector('.cover')||document.querySelector('.m')||document.querySelector('.doc');
 const rb=root.getBoundingClientRect();
 const bad=[]; let deepest=0, deepEl='';
 for(const e of root.querySelectorAll('*')){
   const cs=getComputedStyle(e);
   if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<0.05) continue;
   if(cs.position==='absolute'&&/paper|grain|tex|mesh|scrim|warm|dim|spot|plate|deep-|vignette|light-|crop/.test((e.className||'').toString())) continue;
   let b; try{b=e.getBoundingClientRect();}catch(x){continue;}
   if(b.width<2||b.height<2) continue;
   // 墨迹下界：盒子底 + (scrollHeight-盒高) 取大
   const inkBottom=Math.max(b.bottom, b.top+Math.min(e.scrollHeight, b.height+60));
   if(inkBottom>rb.bottom+1.5||b.right>rb.right+1.5||b.left<rb.left-1.5){
     bad.push({tag:e.tagName.toLowerCase(),cls:(e.className||'').toString().slice(0,20),
       txt:(e.textContent||'').trim().slice(0,20),
       overB:Math.round(Math.max(0,inkBottom-rb.bottom)),overR:Math.round(Math.max(0,b.right-rb.right)),
       overL:Math.round(Math.max(0,rb.left-b.left))});
   }
   if(b.bottom>deepest){deepest=b.bottom;deepEl=(e.className||'').toString().slice(0,20)||e.tagName;}
 }
 return {frame:[Math.round(rb.width),Math.round(rb.height)],deepest:Math.round(deepest),deepEl:deepEl,bad:bad};
}
"""
res={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in sorted(glob.glob('out/*.html')):
        pg=b.new_page(viewport={'width':1440,'height':900})
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/'))
        pg.wait_for_timeout(420)
        res[os.path.basename(f)]=pg.evaluate(JS); pg.close()
    b.close()
io.open('audit/past.json','w',encoding='utf-8').write(json.dumps(res,ensure_ascii=False,indent=1))
print('%-16s %-11s %8s %-18s %s'%('file','frame','最深底','最深元素','出血元素数'))
for k,v in res.items():
    print('%-16s %-11s %8d %-18s %d'%(k,str(v['frame']),v['deepest'],v['deepEl'],len(v['bad'])))
    for x in v['bad'][:4]:
        print('      %-6s .%-18s %-20s 下溢%d 右溢%d 左溢%d'%(x['tag'],x['cls'],x['txt'] or '-',x['overB'],x['overR'],x['overL']))

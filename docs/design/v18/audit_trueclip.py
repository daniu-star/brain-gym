# -*- coding: utf-8 -*-
"""只报「真的看不见」的裁切：祖先 overflow 非 visible 且元素超出其 padding box。"""
import io,json,glob,os
from playwright.sync_api import sync_playwright
JS=r"""
()=>{
 const bad=[];
 const all=[...document.querySelectorAll('body *')];
 for(const e of all){
   const b=e.getBoundingClientRect();
   if(b.width<2||b.height<2) continue;
   const cs=getComputedStyle(e);
   if(cs.display==='none'||cs.visibility==='hidden'||parseFloat(cs.opacity)<0.05) continue;
   let p=e.parentElement, guard=0, clip=null;
   while(p && guard++<14){
     const ps=getComputedStyle(p);
     if(ps.overflow!=='visible'||ps.overflowX!=='visible'||ps.overflowY!=='visible'){
       const pb=p.getBoundingClientRect();
       if(b.right>pb.right+1.5||b.bottom>pb.bottom+1.5||b.left<pb.left-1.5||b.top<pb.top-1.5){
         clip={box:[Math.round(pb.width),Math.round(pb.height)],
               out:{L:Math.round(Math.max(0,pb.left-b.left)),R:Math.round(Math.max(0,b.right-pb.right)),
                    T:Math.round(Math.max(0,pb.top-b.top)),B:Math.round(Math.max(0,b.bottom-pb.bottom))},
               pcls:(p.className||'').toString().slice(0,20)};
         break;
       }
     }
     p=p.parentElement;
   }
   if(clip) bad.push({tag:e.tagName.toLowerCase(),cls:(e.className||'').toString().slice(0,22),
     txt:(e.textContent||'').trim().slice(0,24),box:[Math.round(b.width),Math.round(b.height)],
     at:[Math.round(b.left),Math.round(b.top)],clip:clip});
 }
 return bad;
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
io.open('audit/trueclip.json','w',encoding='utf-8').write(json.dumps(res,ensure_ascii=False,indent=1))
tot=0
for k,v in res.items():
    if not v: continue
    tot+=len(v); print('== %s  真裁切 %d'%(k,len(v)))
    for x in v[:6]:
        print('   %-6s .%-20s %-22s 被 .%s 切 %s'%(x['tag'],x['cls'],x['txt'] or '-',x['clip']['pcls'],
              {kk:vv for kk,vv in x['clip']['out'].items() if vv}))
print('\n真裁切合计 %d 处'%tot)

# -*- coding: utf-8 -*-
"""量每屏：内容自然高度 vs 画框高度。差值 >0 就是被压扁/被截断的量。"""
import io,json,glob,os
from playwright.sync_api import sync_playwright
JS=r"""
()=>{
 const root=document.querySelector('.screen')||document.querySelector('.cover')||document.querySelector('.doc')||document.querySelector('.m');
 if(!root)return null;
 const rb=root.getBoundingClientRect();
 const cs=getComputedStyle(root);
 let maxB=0,lab='',overflowCut=[];
 const walk=(e)=>{
   for(const k of e.children){
     const ks=getComputedStyle(k);
     if(ks.display==='none'||ks.visibility==='hidden')continue;
     if(ks.position==='absolute'||ks.position==='fixed'){ walk(k); continue; }
     const b=k.getBoundingClientRect();
     if(b.height>0){ const mb=parseFloat(ks.marginBottom)||0;
       if(b.bottom+mb>maxB){maxB=b.bottom+mb;lab=(k.className||k.tagName).toString().slice(0,24);} }
     // 只报“祖先 overflow 非 visible 且子元素越出”的真裁切
     if(ks.overflow!=='visible'&&ks.overflow!=='clip'){
       const pb=parseFloat(ks.paddingBottom)||0;
       for(const c of k.children){
         const cb=c.getBoundingClientRect();
         const over=cb.bottom-(b.bottom-pb);
         if(over>2) overflowCut.push([(c.className||c.tagName).toString().slice(0,22),Math.round(over)]);
       }
     }
     walk(k);
   }
 };
 walk(root);
 return {frame:[Math.round(rb.width),Math.round(rb.height)],
   contentBottom:Math.round(maxB), lastLabel:lab,
   over:Math.round(maxB-rb.bottom), cut:overflowCut.slice(0,6)};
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
io.open('audit/overflow18.json','w',encoding='utf-8').write(json.dumps(res,ensure_ascii=False,indent=1))
print('%-18s %-12s %8s %8s %6s'%('file','frame','lastBottom','over','cut'))
tot=0;bad=0;badcut=0
for k,v in res.items():
    if not v: print(k,'NO ROOT'); continue
    tot+=1; flag=''
    if v['over']>0: bad+=1; flag='  <<< 溢出画框'
    if v['cut']: badcut+=1; flag+='  <<< 真裁切'
    print('%-18s %-12s %8d %8d %6d%s'%(k,str(v['frame']),v['contentBottom'],v['over'],len(v['cut']),flag))
    for c in v['cut']: print('      裁切:',c)
print('\n溢出画框 %d/%d ; 含真裁切 %d/%d'%(bad,tot,badcut,tot))

# -*- coding: utf-8 -*-
import io, json, sys, glob, os
from playwright.sync_api import sync_playwright
files = sorted(glob.glob('out/*.html'))
res=[]
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for f in files:
        pg=b.new_page(viewport={'width':1440,'height':900})
        pg.goto('file:///'+os.path.abspath(f).replace('\\','/')); pg.wait_for_timeout(180)
        d=pg.evaluate("""() => {
          const out={a:0,btn:0,nohref:0,focus:0,small:[],btns:0};
          document.querySelectorAll('a').forEach(a=>{out.a++;
            if(!a.hasAttribute('href')) out.nohref++;
            const r=a.getBoundingClientRect();
            if(r.width>0&&r.height>0&&(r.width<44||r.height<44)) out.small.push([a.textContent.trim().slice(0,10),Math.round(r.width),Math.round(r.height)]);});
          out.btn=document.querySelectorAll('button').length;
          return out; }""")
        d['f']=os.path.basename(f); res.append(d); pg.close()
    b.close()
print('page                 a  btn nohref  <44px targets')
for r in res:
    print('%-20s %3d %3d %6d   %s' % (r['f'][:20], r['a'], r['btn'], r['nohref'], r['small'][:6]))
json.dump(res, io.open('audit/a11y.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)

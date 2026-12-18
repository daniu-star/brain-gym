# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright
JS = r"""
() => {
  const vis=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const skip=/paper-grain|paper-tex|paper-light|grad-mesh|light-main|light-return|deep-grain|deep-wash|vignette|tex-glass|tex-cloth|crop|scrim|warm|plate/;
  const R={splits:[], cross:[], rows:0, cols:0};
  // 找所有「两栏容器」：display grid 且恰好 2 列、或 flex row 且恰好 2 个子块
  const containers=[];
  for(const e of document.querySelectorAll('body *')){
    if(!vis(e)) continue;
    const c=(e.className||'').toString(); if(skip.test(c)) continue;
    const s=getComputedStyle(e), r=e.getBoundingClientRect();
    const kids=[...e.children].filter(k=>vis(k)&&!skip.test((k.className||'').toString())
      &&getComputedStyle(k).position!=='absolute'&&getComputedStyle(k).position!=='fixed');
    if(kids.length<2) continue;
    if(r.width*r.height < 1440*900*0.08) continue;
    let two=false;
    if(s.display==='grid'){ const gtc=s.gridTemplateColumns.split(' ').filter(x=>x&&x!=='0px');
      if(gtc.length===2) two='cols'; else if(gtc.length===1 && kids.length>=2) two='rows'; }
    if(s.display==='flex'){ if(s.flexDirection.startsWith('row')&&kids.length===2) two='cols';
      else if(s.flexDirection.startsWith('column')) two='rows'; }
    if(two){ containers.push({cls:c.slice(0,20),dir:two,box:[Math.round(r.width),Math.round(r.height)],
      kids:kids.map(k=>{const b=k.getBoundingClientRect();return [Math.round(b.width),Math.round(b.height)];})}); }
  }
  R.splits=containers;
  R.cols=containers.filter(c=>c.dir==='cols').length;
  R.rows=containers.filter(c=>c.dir==='rows').length;
  // 跨栏元素：一个元素横向横跨两栏分界线（在 cols 容器里且宽度 > 容器宽 60%）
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
io.open('audit/cross.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
tc=tr=0
for d in out:
    tc+=d['cols']; tr+=d['rows']
    print('%-15s 二栏容器=%d  二段容器=%d  %s'%(d['file'],d['cols'],d['rows'],
      ' '.join('%s:%s%s'%(c['cls'].split()[0] if c['cls'] else '?',c['dir'],c['kids']) for c in d['splits'])))
print('\n**合计 二栏 %d / 二段 %d**'%(tc,tr))

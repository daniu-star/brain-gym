# -*- coding: utf-8 -*-
import io, json, glob, os
from playwright.sync_api import sync_playwright

JS = r"""
() => {
  const shown = e => {const s=getComputedStyle(e), r=e.getBoundingClientRect();
    return r.width>2&&r.height>2&&s.display!=='none'&&s.visibility!=='hidden'&&parseFloat(s.opacity)>0.06;};
  const skip = e => /paper-tex|paper-light|paper-grain|grad-mesh|light-main|light-return|tex-glass|tex-cloth|vignette|deep-wash|deep-grain|crop|cropable/.test((e.className||'').toString());
  // 收集「布局容器」：display 为 grid/flex 且子元素数>=2 且自身面积>=屏面积 8%
  const H = document.body.scrollHeight, W = document.body.scrollWidth;
  const out=[];
  for (const e of document.querySelectorAll('body *')) {
    if(!shown(e) || skip(e)) continue;
    const s=getComputedStyle(e), r=e.getBoundingClientRect();
    if(!/grid|flex/.test(s.display)) continue;
    const kids=[...e.children].filter(k=>shown(k)&&!skip(k));
    if(kids.length<2) continue;
    if(r.width*r.height < W*H*0.06) continue;
    const kr=kids.map(k=>k.getBoundingClientRect());
    const dir = s.display==='grid'
      ? (s.gridTemplateColumns.split(' ').length>1 ? 'cols' : 'rows')
      : (s.flexDirection.startsWith('row')?'cols':'rows');
    out.push({cls:(e.className||'').toString().slice(0,24), disp:s.display, dir:dir, n:kids.length,
      box:[Math.round(r.width),Math.round(r.height)],
      gtc:s.gridTemplateColumns.slice(0,40),
      areas:kr.map(k=>Math.round(k.width)+'x'+Math.round(k.height))});
  }
  return {W,H,containers:out};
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
io.open('audit/macro.json','w',encoding='utf-8').write(json.dumps(out,ensure_ascii=False,indent=1))
tall=[0,0,0]
for d in out:
    c=d['containers']; cols=sum(1 for x in c if x['dir']=='cols'); rows=sum(1 for x in c if x['dir']=='rows')
    tall[0]+=cols; tall[1]+=rows
    print('%-15s %dx%-5d C=%-2d R=%-2d  %s'%(d['file'],d['W'],d['H'],cols,rows,
      ' '.join('%s:%s'%(x['cls'].split()[0] if x['cls'] else '?', x['dir']) for x in c)))
print('\n合计：左右切分容器 %d 个，上下堆叠容器 %d 个'%(tall[0],tall[1]))

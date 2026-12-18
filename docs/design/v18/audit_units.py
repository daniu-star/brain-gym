# -*- coding: utf-8 -*-
"""找内联 style 里缺单位的位置声明（left:470 这类，浏览器整条丢弃）。"""
import io,re,glob,os,json
PROP=r'(left|top|right|bottom|margin-left|margin-top|margin-right|margin-bottom|width|height|padding-left|padding-top|gap|row-gap|column-gap)'
PAT=re.compile(PROP+r':(-?[0-9]+(?:\.[0-9]+)?)(?=[";\s])')
bad=[]
for f in sorted(glob.glob('src/pages/*.html')):
    for i,line in enumerate(io.open(f,encoding='utf-8').read().split('\n'),1):
        for m in re.finditer(r'style="([^"]*)"',line):
            for mm in PAT.finditer(m.group(1)):
                if float(mm.group(2))==0: continue
                bad.append({'file':os.path.basename(f),'line':i,'prop':mm.group(1),
                            'val':mm.group(2),'style':m.group(1)[:80]})
io.open('audit/units.json','w',encoding='utf-8').write(json.dumps(bad,ensure_ascii=False,indent=1))
print('缺单位的位置声明：%d 处'%len(bad))
for b in bad: print('  %-18s :%-4d %-12s %-6s | %s'%(b['file'],b['line'],b['prop'],b['val'],b['style']))

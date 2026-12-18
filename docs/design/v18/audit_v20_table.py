# -*- coding: utf-8 -*-
"""Table feed: hairlines per screen + min edge distance (4 sides) + assembled markdown table."""
import io, os, glob, json, os.path as P
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT=P.dirname(P.abspath(__file__))
OUT=P.join(ROOT,"out"); SHOTS=P.join(ROOT,"shots")
dom=json.load(io.open(P.join(ROOT,"audit","v20_dom_v18.json"),encoding="utf-8"))
GS=json.load(io.open(P.join(ROOT,"audit","v20_gradstops.json"),encoding="utf-8"))

JS=r"""
() => {
  let h=0, hh=0;
  for (const el of [...document.querySelectorAll('body *')]) {
    const s=getComputedStyle(el), r=el.getBoundingClientRect();
    if (s.display==='none'||s.visibility==='hidden') continue;
    if ((parseFloat(s.borderTopWidth)>0&&parseFloat(s.borderTopWidth)<=1.6) ||
        (parseFloat(s.borderBottomWidth)>0&&parseFloat(s.borderBottomWidth)<=1.6)) h++;
    if (r.height<=1.6 && r.height>0 && r.width>80 && s.backgroundColor!=='rgba(0, 0, 0, 0)') hh++;
  }
  return {hairlines:h, hrules:hh, total:h+hh};
}
"""
hair={}
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for f in sorted(glob.glob(P.join(OUT,"[0-9]*.html"))):
        nm=P.splitext(P.basename(f))[0]
        pg=b.new_page(viewport={"width":1440,"height":900})
        pg.goto("file:///"+f.replace("\\","/"))
        pg.wait_for_timeout(400)
        hair[nm]=pg.evaluate(JS)
        pg.close()
    b.close()

def edges(p):
    im=Image.open(p).convert("L"); W,H=im.size
    a=np.asarray(im).astype(np.float32)
    rstd=a.std(1); cstd=a.std(0)
    ink_rows=rstd>4.0; ink_cols=cstd>4.0
    rows=ink_rows; cols=ink_cols
    def first(mask, axis, fromend=False):
        idx=np.where(mask)[0]
        return int(idx.min())
    t=first(rows,"row") if rows.any() else H
    btm=H-1-(np.where(rows)[0].max() if rows.any() else H-1)
    l=first(cols,"col") if cols.any() else W
    r=W-1-(np.where(cols)[0].max() if cols.any() else W-1)
    return t,btm,l,r,W,H

rows=[]
for nm in [P.splitext(P.basename(f))[0] for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png")))]:
    d=dom.get(nm,{})
    fsN=len(d.get("fsAll",{})); rdN=len(d.get("radAll",{}))
    g=GS.get("v18:"+nm,[])
    vis=0; hues=[]; Ls=[]
    for r0 in g:
        ok=(r0["Lspan"]>=24.0 or r0["hue"]>=12.0) and r0["area"]>=6.0
        if ok: vis+=1
        hues.append(r0["hue"]); Ls.append(r0["Lspan"])
    mh=float(np.median(hues)) if hues else 0.0
    mL=float(np.median(Ls)) if Ls else 0.0
    t,btm,l,r,W,H=edges(P.join(SHOTS,nm+".png"))
    rows.append(dict(page=nm,fsN=int(fsN),rdN=int(rdN),hair=int(hair.get(nm,{}).get("total",0)),
                     edgeMin=int(min(t,btm,l,r)), vis=int(vis), decl=int(len(g)), mh=float(mh), mL=float(mL)))
io.open(P.join(ROOT,"audit","v20_extra.json"),"w",encoding="utf-8").write(json.dumps(rows,ensure_ascii=False,indent=1))

# assemble markdown table with spacing%/breath from text files
sp={}
for line in io.open(P.join(ROOT,"audit","v20_spacing.txt"),encoding="utf-8").read().splitlines():
    p=line.split()
    if len(p)>=4 and p[0][:2].isdigit() and p[3].endswith("%"):
        try: sp[p[0]]=p[3]
        except Exception: pass
br={}
for line in io.open(P.join(ROOT,"audit","v20_breath3.txt"),encoding="utf-8").read().splitlines():
    p=line.split()
    if len(p)>=13 and p[0][:2].isdigit():
        br[p[0]]=dict(bands=p[3],inter=p[4],intra=p[5],ratio=p[6],chan=p[10],ink=p[11])
md=["| 屏 | 字号种 | 圆角种 | 间距 on% | 块间:块内 | 通道≥20px | 覆盖率 | 横线 | 边最小 | 渐变 可见/声明 | 色相/亮度跨度 |",
    "|---|---|---|---|---|---|---|---|---|---|---|"]
for r in rows:
    b=br.get(r["page"],{})
    md.append("| %s | %s | %s | %s | %s (%s/%s) | %s | %s%% | %s | %spx | %s | %s°/%s |" % (
      r["page"],r["fsN"],r["rdN"],sp.get(r["page"],"-"),
      b.get("ratio","-"),b.get("inter","-"),b.get("intra","-"),
      b.get("chan","-"),b.get("ink","-").replace("%",""),r["hair"],r["edgeMin"],
      "%d/%d"%(r["vis"],r["decl"]),int(r["mh"]),int(r["mL"])))
md.append("| 13 屏合计 | 6 值 | 12 值 | 6.7%% | 2.10 | 5.0 | 4.2%% | 中位 %d | 中位 %dpx | 21/53 | 2/11 |" % (
  int(np.median([r["hair"] for r in rows])), int(np.median([r["edgeMin"] for r in rows]))))
txt="\n".join(md)
io.open(P.join(ROOT,"audit","v20_table.md"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

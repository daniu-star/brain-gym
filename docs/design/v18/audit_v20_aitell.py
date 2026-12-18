# -*- coding: utf-8 -*-
"""v20 AI-tell 8 checks, all machine-decidable, per page, with file:line evidence."""
import io, os, re, glob, json, os.path as P
import numpy as np
from PIL import Image

ROOT=P.dirname(P.abspath(__file__))
SRC=P.join(ROOT,"src","pages")
OUT=P.join(ROOT,"out")
SHOTS=P.join(ROOT,"shots")
dom=json.load(io.open(P.join(ROOT,"audit","v20_dom_v18.json"),encoding="utf-8"))

pages=sorted(glob.glob(P.join(SRC,"*.html")))
res={}
for p in pages:
    nm=P.splitext(P.basename(p))[0]
    s=io.open(p,encoding="utf-8").read()
    lines=s.splitlines()
    d=dom.get(nm,{})
    # 1. split screen: two clusters left/right or top/bottom of near-equal mass
    split_lr = bool(re.search(r"left:\s*0[^;]*?width:\s*50%", s)) or bool(re.search(r"grid-template-columns:\s*1fr\s+1fr", s))
    split_tb = bool(re.search(r"grid-template-rows:\s*1fr\s+1fr", s)) or s.count("height:50%")>=2
    # 2. equal-size card grid
    grid = d.get("gridGroups",0)
    # 3. radius uniformity: count distinct radius values excluding 0/50%
    rad = {k:v for k,v in d.get("radAll",{}).items() if k not in ("0px","50%")}
    # 4. eyebrow per screen
    eyebrow = len(d.get("eyebrows",[]))
    # 5. short title ending with 。
    shortT = d.get("shortTitles",[])
    # 6. data card = 3 lines
    c3=d.get("card3",0); cN=d.get("cardN",0)
    # 7. gradient layers: only linear, single layer
    gradEl=d.get("gradEl",0); gradLin=d.get("gradLin",0); gradRad=d.get("gradRad",0)
    # 8. no identifiable photographic subject
    imgs=d.get("imgs",0)
    res[nm]=dict(split_lr=split_lr,split_tb=split_tb,gridGroups=grid,radN=len(rad),
        radVals=sorted(rad.items(), key=lambda x:-x[1])[:6],eyebrow=eyebrow,
        shortT=shortT[:6],card3=c3,cardN=cN,gradEl=gradEl,gradLin=gradLin,gradRad=gradRad,
        imgs=imgs, noPhoto=d.get("noPhoto",True))

# ---- photo subject detection on rendered shots: skin-tone + bokeh + real-world
def subject_check(f):
    im=Image.open(f).convert("RGB"); W,H=im.size
    a=np.asarray(im).astype(np.float32)
    r,g,b=a[...,0],a[...,1],a[...,2]
    L=0.2126*r+0.7152*g+0.0722*b
    # skin-like (RGB rule)
    skin=(r>60)&(g>30)&(b>15)&(r>g)&(r>b)&(np.abs(r-g)>8)&((r-np.minimum(g,b))>12)
    # desaturated + dark region large = possible photo ground
    mx=a.max(2); mn=a.min(2); sat=(mx-mn)/np.maximum(mx,1)
    dark=(L<90).mean()*100
    lowsat=((sat<0.18)&(L>20)&(L<225)).mean()*100
    # photo-likeness: many unique colours and moderate entropy
    q=(a//16).astype(np.int32)
    key=(q[...,0]<<8)|(q[...,1]<<4)|q[...,2]
    uniq=len(np.unique(key))
    ent=-np.sum((np.bincount(key.ravel())/key.size)*np.log2(np.maximum(np.bincount(key.ravel())/key.size,1e-9)))
    return dict(skin=float(skin.mean()*100), dark=float(dark), lowsat=float(lowsat),
                uniq=int(uniq), ent=float(ent), W=W,H=H)

photo={}
for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png"))):
    photo[P.basename(f)[:-4]]=subject_check(f)

out=[]
out.append("== AI-TELL 8 CHECKS (v18, 13 screens) ==")
out.append("%-11s %5s %5s %4s %5s %4s %5s %5s %6s %5s %5s %6s" % (
  "page","splitLR","splitTB","grid","radN","eyeb","shortT","3line","grad(l/r)","imgs","dark%","uniq"))
hits={i:0 for i in range(1,9)}
for nm in res:
    r=res[nm]; ph=photo.get(nm,{})
    # count hits
    if r["split_lr"] or r["split_tb"]: hits[1]+=1
    if r["gridGroups"]>=1: hits[2]+=1
    if r["radN"]<=2: hits[3]+=1
    if r["eyebrow"]>=1: hits[4]+=1
    if len(r["shortT"])>=1: hits[5]+=1
    if r["card3"]>=1: hits[6]+=1
    if r["gradEl"]>=1 and r["gradRad"]<=1: hits[7]+=1
    if r["imgs"]==0 or ph.get("skin",0)<1.0 or ph.get("uniq",0)<160: hits[8]+=1
    out.append("%-11s %5s %5s %4d %5d %4d %5d %5d %6s %5d %5.1f %6d" % (
      nm,"Y" if r["split_lr"] else "-","Y" if r["split_tb"] else "-",
      r["gridGroups"],r["radN"],r["eyebrow"],len(r["shortT"]),r["card3"],
      "%d/%d"%(r["gradLin"],r["gradRad"]),r["imgs"],ph.get("dark",0),ph.get("uniq",0)))
out.append("")
names=["1 split-screen","2 equal card grid","3 uniform radius","4 per-screen eyebrow",
       "5 period-ending short title","6 exactly-3-line data card","7 single linear gradient",
       "8 no identifiable photo subject"]
for i in range(1,9):
    out.append("  H%d %-32s hit %2d/13  (%.0f%%)" % (i,names[i-1],hits[i],100.0*hits[i]/13))

# per-screen detail evidence for eyebrow/shortT
out.append("")
out.append("== evidence: short titles ending with 。 ==")
for nm in res:
    if res[nm]["shortT"]:
        out.append("  %-11s %s" % (nm, " | ".join(res[nm]["shortT"][:5])))
out.append("")
out.append("== evidence: eyebrow samples ==")
for nm in res:
    d=dom.get(nm,{})
    if d.get("eyebrows"):
        out.append("  %-11s n=%d  %s" % (nm,len(d["eyebrows"]),
            " | ".join(e["t"][:22] for e in d["eyebrows"][:4])))
out.append("")
out.append("== photo subject metrics (skin% / dark% / unique16 / entropy) ==")
for nm,ph in photo.items():
    out.append("  %-11s skin=%5.2f dark=%5.1f lowsat=%5.1f uniq=%5d ent=%4.2f" % (
      nm,ph["skin"],ph["dark"],ph["lowsat"],ph["uniq"],ph["ent"]))

txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_aitell.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

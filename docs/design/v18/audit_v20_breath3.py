# -*- coding: utf-8 -*-
"""v20 breathing v3: row-energy bands -> block gaps vs intra gaps, whitespace channels."""
import io, os, glob, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT = P.dirname(P.abspath(__file__))
SHOTS = P.join(ROOT, "shots")

def lum(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]

def sobel(a):
    gx=np.zeros_like(a); gy=np.zeros_like(a)
    gx[:,1:-1]=a[:,2:]-a[:,:-2]; gy[1:-1,:]=a[2:,:]-a[:-2,:]
    return np.hypot(gx,gy)

rows=[]
for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png"))):
    name=P.basename(f)[:-4]
    im=Image.open(f).convert("RGB"); W,H=im.size
    a=np.asarray(im).astype(np.float32); L=lum(a)
    e=sobel(L)
    # text energy: edges above 30 (text/structure), ignore gentle photo gradients
    te=(e>30).mean(1)                      # per-row fraction of strong edges
    p95=np.percentile(te,95)
    thr=max(0.010, p95*0.10)
    on = te > thr
    # bands
    bands=[]; i=0
    while i<H:
        if on[i]:
            j=i
            while j<H and on[j]: j+=1
            bands.append((i,j-i)); i=j
        else: i+=1
    # merge bands separated by < 24 px (a single text block's line gaps)
    merged=[]
    for b in bands:
        if merged and b[0]-(merged[-1][0]+merged[-1][1]) < 24:
            s=merged[-1][0]; e2=b[0]+b[1]; merged[-1]=(s,e2-s)
        else: merged.append(b)
    bands=[b for b in merged if b[1]>=8]
    gaps=[bands[k+1][0]-(bands[k][0]+bands[k][1]) for k in range(len(bands)-1)]
    gaps=[g for g in gaps if g>=4]
    inter = gaps  # between separate merged blocks
    # intra: line pitch inside bands
    intra=[]
    for (pos,ln) in bands:
        seg = on[pos:pos+ln]
        # runs of "off" inside a band shouldn't exist post-merge; measure line count
        k=0; starts=[]
        while k<len(seg):
            if seg[k]:
                j=k
                while j<len(seg) and seg[j]: j+=1
                starts.append(k); k=j
            else: k+=1
        intra += list(np.diff(starts)) if len(starts)>1 else []
    outerT = bands[0][0] if bands else 0
    outerB = H-(bands[-1][0]+bands[-1][1]) if bands else 0
    # horizontal whitespace channels (rows with te below thr) length>=20
    big=[g for g in gaps if g>=20]
    rows.append(dict(name=name,W=W,H=H,bands=len(bands),
        inter_med=float(np.median(inter)) if inter else 0,
        inter_max=max(inter) if inter else 0,
        inter_min=min(inter) if inter else 0,
        intra_med=float(np.median(intra)) if intra else 0,
        outerT=outerT, outerB=outerB,
        big=len(big), bigmax=max(big) if big else 0,
        ink=float((e>30).mean()*100)))

out=[]
out.append("%-11s %5s %5s %6s %6s %6s %6s %6s %6s %6s %6s %6s" % (
 "screen","W","H","bands","interMd","intraMd","ratio","interMax","outerT","outerB","chan20","ink%"))
for r in rows:
    ratio=r["inter_med"]/r["intra_med"] if r["intra_med"] else 0
    out.append("%-11s %5d %5d %6d %6.1f %6.1f %6.2f %6d %6d %6d %6d %6.2f" % (
      r["name"],r["W"],r["H"],r["bands"],r["inter_med"],r["intra_med"],ratio,
      r["inter_max"],r["outerT"],r["outerB"],r["big"],r["ink"]))
med=lambda k: float(np.median([r[k] for r in rows if r["H"]>1000 or True]))
out.append("")
out.append("MEDIAN inter=%.1f intra=%.1f ratio=%.2f outerT=%.0f outerB=%.0f chan20=%.1f" % (
  med("inter_med"),med("intra_med"),
  med("inter_med")/med("intra_med") if med("intra_med") else 0, med("outerT"),med("outerB"),med("big")))
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_breath3.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

# -*- coding: utf-8 -*-
"""v20 breathing v2: edge-based emptiness (robust on photo pages)."""
import io, os, glob, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT = P.dirname(P.abspath(__file__))
SHOTS = P.join(ROOT, "shots")

def lum(a):
    return 0.2126*a[...,0] + 0.7152*a[...,1] + 0.0722*a[...,2]

def edge_map(im):
    g = im.convert("L")
    # sobel
    a = np.asarray(g).astype(np.float32)
    gx = np.zeros_like(a); gy = np.zeros_like(a)
    gx[:,1:-1] = a[:,2:]-a[:,:-2]
    gy[1:-1,:] = a[2:,:]-a[:-2,:]
    mag = np.hypot(gx,gy)
    return mag, a

def dilate(m, k):
    out = m.copy()
    for dy in range(-k,k+1):
        for dx in range(-k,k+1):
            if dy==0 and dx==0: continue
            out |= np.roll(np.roll(m,dy,0),dx,1)
    return out

rows=[]
detail=[]
for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png"))):
    name = P.basename(f)[:-4]
    im = Image.open(f).convert("RGB")
    W,H = im.size
    a = np.asarray(im).astype(np.float32)
    L = lum(a)
    mag, g = edge_map(im)
    # text/edge pixels: strong local contrast
    e = mag > 26.0
    # smooth panels have no strong edges; so "occupied" = edge OR busy texture (local std high)
    sq = Image.fromarray(L.astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
    blur = np.asarray(sq).astype(np.float32)
    dev = np.abs(L-blur)
    busy = np.asarray(Image.fromarray((np.clip(dev*4,0,255)).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(21))).astype(np.float32)/255.0
    busy = busy > 0.28
    occ = dilate(e | busy, 5)
    cov = occ.mean()*100
    rp = occ.mean(1)
    # gap = run of unoccupied rows
    gaps=[]; i=0
    while i<H:
        if not occ[i].any():
            j=i
            while j<H and not occ[j].any(): j+=1
            gaps.append((i,j-i)); i=j
        else: i+=1
    big = [ln for pos,ln in gaps if ln>=10 and pos>4 and pos+ln<H-4]
    # classify: inter-block (both sides dense) vs intra-block
    inter=[]; intra=[]
    for pos,ln in gaps:
        if ln<10 or pos<=4 or pos+ln>=H-4: continue
        up = rp[max(0,pos-16):pos].mean(); dn = rp[pos+ln:pos+ln+16].mean()
        if up>0.30 and dn>0.30: inter.append(ln)
        else: intra.append(ln)
    # visible horizontal rules: nearly-full-width 1px lines whose L differs from ±3 rows
    full = []
    for y in range(3,H-3):
        row = L[y]; up = L[y-3]; dn = L[y+3]
        d = np.abs(row-(up+dn)/2)
        if (d>4.0).mean() > 0.55:   # >55% width shows the line
            full.append(y)
    # group
    cnt=0; last=-99
    for y in full:
        if y-last>8: cnt+=1
        last=y
    # content bbox from occ
    ys,xs = np.where(occ)
    edge_min = min(ys.min(), xs.min(), H-1-ys.max(), W-1-xs.max()) if len(ys) else 0
    # outer margins: top/bottom/left/right whitespace depth
    def depth(profile):
        k=0
        for v in profile:
            if v: break
            k+=1
        return k
    dT = depth(occ.any(1)); dB = depth(occ.any(1)[::-1])
    dL = depth(occ.any(0)); dR = depth(occ.any(0)[::-1])
    # whitespace fraction = rows/cols fully empty
    empty_rows = np.mean([not occ[y].any() for y in range(H)])*100
    rows.append(dict(name=name,W=W,H=H,cov=cov,inter=inter,intra=intra,
        rules=cnt,edge=edge_min,dT=dT,dB=dB,dL=dL,dR=dR,empty_rows=empty_rows))
    detail.append((name, sorted(inter,reverse=True)[:6], sorted(intra,reverse=True)[:6]))

out=[]
out.append("%-11s %4s %4s %7s %7s %7s %6s %6s %5s %5s %5s %5s %6s" % (
 "screen","W","H","cov%","emptyR%","interMed","intraMd","ratio","rules","mT","mB","mL","mR"))
for r in rows:
    im_ = float(np.median(r["inter"])) if r["inter"] else 0
    ia_ = float(np.median(r["intra"])) if r["intra"] else 0
    ratio = im_/ia_ if ia_ else 0
    out.append("%-11s %4d %4d %7.1f %7.1f %7.1f %6.1f %6.2f %5d %5d %5d %5d %5d" % (
      r["name"],r["W"],r["H"],r["cov"],r["empty_rows"],im_,ia_,ratio,r["rules"],
      r["dT"],r["dB"],r["dL"],r["dR"]))
out.append("")
out.append("== top inter-block / intra-block gaps (px) ==")
for name,inter,intra in detail:
    out.append("%-11s inter=%s  intra=%s" % (name,inter,intra))
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_breath2.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

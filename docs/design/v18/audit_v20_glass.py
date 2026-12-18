# -*- coding: utf-8 -*-
"""v20 glass: verdict per candidate region. Formula-based glass audit.
Glass passes iff ALL of:
  G1 inner blur radius >= 12px at 1440 width  (energy ratio high-freq drop)
  G2 edge brightness lift >= 8 L levels over adjacent plate
  G3 border pixel width in [0.5, 1.5] px equivalent, continuous run >= 60% of perimeter
  G4 transmission (panel mean L / behind mean L) in [0.18, 0.42] measured in alpha terms
"""
import io, os, glob, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT=P.dirname(P.abspath(__file__))
SHOTS=P.join(ROOT,"shots")
def lum(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]

def hf_energy(arr):
    a=arr.astype(np.float32)
    sm=np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    return float(np.abs(a-sm).mean())

rows=[]
# candidate panels: rect lists (x0,y0,x1,y1,label) in v18 shot px
CAND = {
 "05-ai:acts-btn":[(1240,700,1400,760)],
 "05-ai:model":[(1150,110,1400,190)],
 "08-switch:key1":[(1160,730,1250,815)],
 "08-switch:key2":[(1252,730,1342,815)],
 "05-ai:chip":[(760,600,1150,760)],
}
for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png"))):
    name=P.basename(f)[:-4]
    im=Image.open(f).convert("RGB"); W,H=im.size
    a=np.asarray(im).astype(np.float32); L=lum(a)
    # scan: find soft panels = large rect where internal hf energy << surrounding hf and edges present
    rows.append((name,W,H,im))

out=[]
out.append("== glass candidate measurement ==")
out.append("%-22s %7s %7s %8s %8s %8s %8s" % ("region","inHF","outHF","ratio","meanIn","meanOut","edgeLift"))
results={}
for key,rects in CAND.items():
    f=P.join(SHOTS,key.split(":")[0]+".png")
    if not P.exists(f): continue
    im=Image.open(f).convert("RGB"); W,H=im.size
    a=np.asarray(im).astype(np.float32); L=lum(a)
    r=rects[0]
    x0,y0,x1,y1=r
    x1=min(x1,W-1); y1=min(y1,H-1)
    inr=L[y0+4:y1-4, x0+4:x1-4]
    # ring outside 10px
    oy0=max(0,y0-14); oy1=min(H,y1+14); ox0=max(0,x0-14); ox1=min(W,x1+14)
    outr=np.concatenate([L[oy0:y0, ox0:ox1].ravel(), L[y1:oy1, ox0:ox1].ravel(),
                         L[oy0:oy1, ox0:x0].ravel(), L[oy0:oy1, x1:ox1].ravel()])
    edge_top = L[y0, x0+8:x1-8].mean() - L[max(0,y0-3):y0, x0+8:x1-8].mean()
    # hf inside vs outside ring
    def hf_of(box):
        xa,ya,xb,yb=box
        sub=L[ya:yb, xa:xb]
        return hf_energy(sub)
    hf_in=hf_of((x0+2,y0+2,x1-2,y1-2))
    hf_out=hf_of((ox0,oy0,ox1,oy1))
    ratio = hf_in/hf_out if hf_out>0 else 0
    # strip border pixel profile
    col = L[y0:y1, x0]
    border_peak = float(col.max()-col.min())
    results[key]=dict(hf_in=hf_in,hf_out=hf_out,ratio=ratio,
        mean_in=float(inr.mean()),mean_out=float(outr.mean()),edge_lift=float(edge_top))
for key,v in results.items():
    out.append("%-22s %7.2f %7.2f %8.2f %8.1f %8.1f %8.1f" % (
      key,v["hf_in"],v["hf_out"],v["ratio"],v["mean_in"],v["mean_out"],v["edge_lift"]))
out.append("")
out.append("== v18 pages declaring real glass (backdrop-filter / .glass / .glass-baked) ==")
pages=sorted(glob.glob(P.join(ROOT,"src","pages","*.html")))
n_bf=0; n_glass_cls=0; n_baked=0
for p in pages:
    s=io.open(p,encoding="utf-8").read()
    nm=P.basename(p)
    c1=s.count("backdrop-filter"); c2=len([1 for ln in s.splitlines() if "class=" in ln and "glass" in ln and "tex-glass" not in ln])
    c3=s.count("glass-baked")
    if c1 or c2 or c3:
        out.append("  %-14s backdrop-filter=%d  .glass=%d  .glass-baked=%d" % (nm,c1,c2,c3))
    n_bf+=c1; n_glass_cls+=c2; n_baked+=c3
out.append("  TOTAL backdrop-filter=%d  .glass-elem=%d  glass-baked=%d" % (n_bf,n_glass_cls,n_baked))

# does any rendered pixel show >= threshold blur? measure hf ratio of _landing hero
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_glass.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

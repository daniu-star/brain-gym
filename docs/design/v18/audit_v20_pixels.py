# -*- coding: utf-8 -*-
"""v20: breathing / gradient / glass pixel census on v18 shots."""
import io, os, glob, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT = P.dirname(P.abspath(__file__))
SHOTS = P.join(ROOT, "shots")

def lum(a):
    # a: HxWx3 float 0..255
    return 0.2126*a[...,0] + 0.7152*a[...,1] + 0.0722*a[...,2]

def hsv(a):
    arr = a/255.0
    mx = arr.max(2); mn = arr.min(2); d = mx-mn
    # hue
    h = np.zeros_like(mx)
    m = d > 1e-6
    r,g,b = arr[...,0],arr[...,1],arr[...,2]
    idx = m & (mx==r); h[idx] = ((g-b)[idx]/d[idx]) % 6
    idx = m & (mx==g); h[idx] = ((b-r)[idx]/d[idx]) + 2
    idx = m & (mx==b); h[idx] = ((r-g)[idx]/d[idx]) + 4
    return h*60.0, np.where(mx>0, d/np.maximum(mx,1e-6), 0), mx

def circ_span(deg):
    """max circular arc covering 90% of samples"""
    if len(deg)==0: return 0.0
    h = np.sort(deg % 360.0)
    if len(h)<2: return 0.0
    d = np.diff(np.concatenate([h, [h[0]+360.0]]))
    # find gap to cut
    k = int(np.argmax(d))
    # rotate so cut
    cut = h[(k+1) % len(h)]
    rot = (h - cut) % 360.0
    rot = np.sort(rot)
    lo = np.percentile(rot,5); hi = np.percentile(rot,95)
    return float(hi-lo)

rows=[]
for f in sorted(glob.glob(P.join(SHOTS,"[0-9]*.png"))):
    name = P.basename(f)[:-4]
    im = Image.open(f).convert("RGB")
    W,H = im.size
    a = np.asarray(im).astype(np.float32)
    L = lum(a)
    # background model: modal color via 16-level histogram on border ring
    ring = np.concatenate([a[0:6].reshape(-1,3), a[-6:].reshape(-1,3),
                           a[:,0:6].reshape(-1,3), a[:,-6:].reshape(-1,3)])
    bg = np.median(ring, axis=0)
    dist = np.abs(a - bg).sum(2)
    content = dist > 26.0          # non-background mask
    cov = content.mean()
    # row profile
    rp = content.mean(1)
    empty = rp < 0.004              # rows with <0.4% content
    # gap runs
    gaps=[]
    i=0
    while i < H:
        if empty[i]:
            j=i
            while j<H and empty[j]: j+=1
            if j-i >= 10: gaps.append((i, j-i))
            i=j
        else: i+=1
    # internal vs inter-block: separate gaps that touch top/bottom edges
    inner = [g for g in gaps if g[0] > 6 and g[0]+g[1] < H-6]
    # "block gaps": gap where both sides are dense rows (>=25% content)
    blockgaps=[]
    for pos,ln in inner:
        up = rp[max(0,pos-12):pos].mean() if pos>0 else 0
        dn = rp[pos+ln:pos+ln+12].mean()
        if up > 0.22 and dn > 0.22: blockgaps.append(ln)
    # distinct horizontal rules: row rows whose L deviates from row neighbours
    rowL = L.mean(1)
    d = np.abs(np.diff(rowL))
    rule_rows = np.where(d > 1.6)[0]
    # group
    groups=0; last=-99
    for r0 in rule_rows:
        if r0-last > 6: groups+=1
        last=r0
    # min edge distance (content bbox)
    ys,xs = np.where(content)
    if len(ys):
        edge = min(ys.min(), xs.min(), H-1-ys.max(), W-1-xs.max())
        bw = xs.max()-xs.min(); bh = ys.max()-ys.min()
    else:
        edge=0; bw=bh=0
    # gradient coverage: smoothed field directional ramp
    sm = np.asarray(Image.fromarray(L.astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))).astype(np.float32)
    gy,gx = np.gradient(sm)
    mag = np.hypot(gx,gy)
    grad_area = float(((mag>0.55)&(mag<5.0)).mean())
    flat_area = float((mag<=0.55).mean())
    # hue stats over saturated pixels
    h,s,v = hsv(a)
    mask = (s>0.10) & (v>0.08)
    hspan = circ_span(h[mask]) if mask.sum()>50 else 0.0
    # luminance span
    p5,p50,p95 = np.percentile(L,[5,50,95])
    # saturation p90 & mean of saturated
    sat_p90 = float(np.percentile(s,90))*100
    sat_mean = float(s.mean())*100
    # glass: bright thin edge + blur inside panel? measure local sharpness map
    lap = np.abs(np.asarray(Image.fromarray(L.astype(np.uint8)).filter(
        ImageFilter.Kernel((3,3), [0,-1,0,-1,4,-1,0,-1,0], scale=1))).astype(np.float32))
    sharp = float(lap.mean())
    # count large soft panels: regions where local std over 24px < 6 and L between p40..p90
    rows.append(dict(name=name,W=W,H=H,cov=cov*100,bg=tuple(int(x) for x in bg),
        gaps=len(gaps), gapmax=max([g[1] for g in gaps], default=0),
        blockgap_med=float(np.median(blockgaps)) if blockgaps else 0.0,
        blockgap_max=max(blockgaps) if blockgaps else 0,
        inner_gap_med=float(np.median(inner)) if inner else 0.0,
        rules=groups, edge=edge, grad_area=grad_area*100, flat=flat_area*100,
        hspan=hspan, Lspan=float(p95-p5), p5=float(p5),p50=float(p50),p95=float(p95),
        sat_p90=sat_p90, sat_mean=sat_mean, sharp=sharp))

out=[]
out.append("%-11s %5s %5s %6s %6s %6s %6s %5s %5s %6s %6s" % (
  "screen","W","Hgap","blockM","innerM","ratio","rules","edge","cov%","grad%","hueSp"))
for r in rows:
    ratio = (r["blockgap_med"]/r["inner_gap_med"]) if r["inner_gap_med"] else 0
    out.append("%-11s %5d %5d %6.0f %6.1f %6.2f %6d %5d %6.1f %6.1f %6.0f" % (
      r["name"],r["W"],r["blockgap_max"],r["blockgap_med"],r["inner_gap_med"],ratio,
      r["rules"],r["edge"],r["cov"],r["grad_area"],r["hspan"]))
out.append("")
out.append("== luminance / saturation ==")
out.append("%-11s %5s %5s %5s %6s %6s %6s" % ("screen","p5","p50","p95","Lspan","sat%","sat90"))
for r in rows:
    out.append("%-11s %5.0f %5.0f %5.0f %6.0f %6.1f %6.1f" % (r["name"],r["p5"],r["p50"],r["p95"],r["Lspan"],r["sat_mean"],r["sat_p90"]))
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_breath.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

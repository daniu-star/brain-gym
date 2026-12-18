# -*- coding: utf-8 -*-
"""Pass 3: grain structure (white noise vs film clump), light-pool count,
hue histogram with spec bins, and the art/ui vs art-sd/ui divergence."""
import os, json, glob
import numpy as np
from PIL import Image, ImageFilter

ROOT = "docs/design/v6"

def load(p):
    im = Image.open(p).convert("RGB")
    return im, np.asarray(im, np.float32)/255.0

def L(a): return 0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]

def grain_struct(a):
    """lag-1 autocorrelation of the residual in the darkest flat area.
    White noise -> ~0 ; real film grain -> 0.2..0.5 (clumped, 2-4px)."""
    g = L(a)
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(g, (3,3))
    # residual vs 3x3 blur
    blur = v.mean(axis=(2,3))
    res = g[1:-1,1:-1] - blur
    dark = blur < np.quantile(blur, .35)
    if dark.sum() < 800: return None
    r = res[dark]
    # neighbour correlation: res[x] vs res[x+1] using pairs both inside dark
    d = dark[1:-1, 1:-1] if dark.shape == res.shape else dark
    pairs_x = dark[:-1,1:-1] & dark[1:,1:-1]
    pairs_y = dark[1:-1,:-1] & dark[1:-1,1:]
    def corr(m, dx, dy):
        if m.sum() < 500: return float('nan')
        A = res[:-1,:][m[:res[:-1,:].shape[0],:]] if False else None
        return None
    # simpler: shifted product over the full dark mask
    a0 = res
    ax = np.roll(res, -1, axis=1); ay = np.roll(res, -1, axis=0)
    mx = dark & np.roll(dark, -1, axis=1)
    my = dark & np.roll(dark, -1, axis=0)
    out = {}
    denom = float((a0[dark]**2).mean()) + 1e-12
    for name, m, b in (("x", mx, ax), ("y", my, ay)):
        if m.sum() > 500:
            out[name] = float((a0[m]*b[m]).mean()/denom)
        else:
            out[name] = float('nan')
    return out

def light_pools(a, n=64, pct=97.5):
    """heavily smooth then find blobs above pct -> real light pools, not texture."""
    g = L(a)
    im = Image.fromarray((g*255).astype(np.uint8)).resize((n, max(1,int(n*g.shape[0]/g.shape[1]))), Image.BOX)
    gs = np.asarray(im.filter(ImageFilter.GaussianBlur(2)), np.float32)/255.0
    thr = np.quantile(gs, pct/100)
    m = gs >= thr
    h, w = m.shape
    seen = np.zeros_like(m, bool); blobs=[]
    ys, xs = np.nonzero(m)
    for y0,x0 in zip(ys,xs):
        if seen[y0,x0]: continue
        st=[(y0,x0)]; seen[y0,x0]=True; pts=[]
        while st:
            y,x=st.pop(); pts.append((y,x))
            for dy,dx in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                ny,nx=y+dy,x+dx
                if 0<=ny<h and 0<=nx<w and m[ny,nx] and not seen[ny,nx]:
                    seen[ny,nx]=True; st.append((ny,nx))
        if len(pts)>=2: blobs.append(pts)
    blobs.sort(key=len, reverse=True)
    # a "second light" = a blob whose peak is >60% of the brightest peak and
    # whose centre is >35% of the frame away from the main one
    info=[]
    for pts in blobs[:4]:
        ys2=[p[0] for p in pts]; xs2=[p[1] for p in pts]
        info.append(dict(n=len(pts), cx=round(float(np.mean(xs2))/w,2), cy=round(float(np.mean(ys2))/h,2),
                         peak=round(float(max(gs[y,x] for y,x in pts)),3)))
    return info

def hue_hist(a):
    mx=a.max(2); mn=a.min(2); d=mx-mn
    r,g,b=a[...,0],a[...,1],a[...,2]
    h=np.zeros_like(mx); m=d>1e-6
    i=m&(mx==r); h[i]=((g-b)[i]/d[i])%6
    i=m&(mx==g); h[i]=((b-r)[i]/d[i])+2
    i=m&(mx==b); h[i]=((r-g)[i]/d[i])+4
    h*=60
    s=np.where(mx>1e-6,d/np.maximum(mx,1e-6),0)
    sel=s>0.10
    if sel.sum()<200: return {}
    hh=h[sel]
    spec_amber=((hh>=15)&(hh<=40)).mean()
    spec_teal=((hh>=165)&(hh<=185)).mean()
    return dict(amber=round(float(spec_amber),3), teal=round(float(spec_teal),3),
                third=round(float(1-spec_amber-spec_teal),3),
                hue_mean=round(float(np.mean(hh)),1),
                hue_sd=round(float(np.std(hh)),1))

print("== A. grain structure: lag-1 autocorrelation in shadows ==")
print("   (white noise ~0 / real film grain 0.2-0.5)")
for label, d, pat in (("raw", "art/raw", "V6-*.png"), ("grade", "art/grade", "V6-*.jpg"), ("ui", "art/ui", "ART-*.jpg")):
    vals=[]
    for p in sorted(glob.glob(os.path.join(ROOT,d,pat))):
        a=load(p)[1]; gs=grain_struct(a)
        if gs: vals.append((os.path.basename(p), gs["x"], gs["y"]))
    if not vals: continue
    xs=np.array([v[1] for v in vals],float); ys=np.array([v[2] for v in vals],float)
    print(f"{label:6} n={len(vals):2d}  lag1_x mean {np.nanmean(xs):+.3f} sd {np.nanstd(xs):.3f}   lag1_y mean {np.nanmean(ys):+.3f} sd {np.nanstd(ys):.3f}")
    for v in vals[:3]:
        print(f"        {v[0]:12} x{v[1]:+.3f} y{v[2]:+.3f}")

print("\n== B. light pools on UI crops (heavy-blurred top 2.5%) ==")
for p in sorted(glob.glob(os.path.join(ROOT,'art','ui','ART-*.jpg'))):
    a=load(p)[1]; info=light_pools(a)
    if not info: continue
    main=info[0]
    far=[i for i in info[1:] if i["peak"]>=main["peak"]*0.60 and (abs(i["cx"]-main["cx"])+abs(i["cy"]-main["cy"]))>0.30]
    print(f"{os.path.basename(p):10} pools={len(info)} main({main['cx']:.2f},{main['cy']:.2f}) peak {main['peak']:.2f}"
          f"  far-bright={len(far)}" + (f"  {far[0]}" if far else ""))

print("\n== C. hue families with the spec's own bins (s>0.10) ==")
print(f"{'id':10}{'amber':>7}{'teal':>7}{'third':>7}{'mean H':>8}{'sd H':>7}")
for p in sorted(glob.glob(os.path.join(ROOT,'art','ui','ART-*.jpg'))):
    a=load(p)[1]; h=hue_hist(a)
    if not h: continue
    flag = "  <-- third>6%" if h["third"]>0.06 else ""
    print(f"{os.path.basename(p):10}{h['amber']:7.2f}{h['teal']:7.2f}{h['third']:7.2f}{h['hue_mean']:8.1f}{h['hue_sd']:7.1f}{flag}")

print("\n== D. art/ui vs art-sd/ui : are the two delivered sets the same? ==")
for i in range(1,17):
    k=f"ART-{i:02d}.jpg"
    p1=os.path.join(ROOT,'art','ui',k); p2=os.path.join(ROOT,'art-sd','ui',k)
    if not (os.path.exists(p1) and os.path.exists(p2)):
        print(f"{k} missing ({os.path.exists(p1)},{os.path.exists(p2)})"); continue
    a1=load(p1)[1]; a2=load(p2)[1]
    s1=a1.shape; s2=a2.shape
    print(f"{k} art {s1[1]}x{s1[0]} lum {L(a1).mean():.3f} | sd {s2[1]}x{s2[0]} lum {L(a2).mean():.3f}"
          + ("   <-- DIFFERENT" if abs(L(a1).mean()-L(a2).mean())>0.01 else ""))

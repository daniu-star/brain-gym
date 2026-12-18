# -*- coding: utf-8 -*-
"""Tune baked-glass recipe until it passes the 4-term glass formula; verify on text-free strips."""
import io, os, json, math, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT=P.dirname(P.abspath(__file__))
OUT=P.join(ROOT,"audit","bake"); os.makedirs(OUT,exist_ok=True)
src=Image.open(P.join(ROOT,"assets","plate","plate-glass-1.jpg")).convert("RGB")
W,H=src.size
TW,TH=1200,800

def hf(a):
    g=Image.fromarray(a.astype(np.uint8)).convert("L")
    b=g.filter(ImageFilter.GaussianBlur(2.5))
    return float(np.abs(np.asarray(g,np.float32)-np.asarray(b,np.float32)).mean())
def Lmean(a):
    return float((0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]).mean())

# reference ground = the same photo darkened to v20 ground level (dark warm)
ground=src.resize((TW,TH),Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.4))
ga=np.asarray(ground).astype(np.float32)*0.55+8.0
ground=Image.fromarray(np.clip(ga,0,255).astype(np.uint8))
ground.save(P.join(OUT,"ground-1200x800.png"))
RAW=src.resize((TW,TH),Image.LANCZOS)
rawhf=hf(np.asarray(RAW).astype(np.float32))
print("raw backdrop hf=%.2f" % rawhf)
gL=Lmean(np.asarray(ground).astype(np.float32)); ghf=hf(np.asarray(ground).astype(np.float32))
print("ground L=%.1f hf=%.2f" % (gL,ghf))

def bake(scale, radius, lift, veil, tintw=0.07, edge=0.72, glow=0.18, tr_target=None):
    sm=src.resize((int(W*scale),int(H*scale)), Image.LANCZOS)
    bl=sm.filter(ImageFilter.GaussianBlur(radius*scale))
    up=bl.resize((TW,TH), Image.BICUBIC)
    a=np.asarray(up).astype(np.float32)
    a=a*(1-veil)+np.array([255.,247.,236.])*veil
    a=np.clip(a,0,255)
    yy,xx=np.mgrid[0:TH,0:TW]
    d=np.minimum.reduce([xx,yy,TW-1-xx,TH-1-yy]).astype(np.float32)
    ring=np.exp(-((d-0.6)**2)/(2*0.9**2))
    gl=np.exp(-(d/(min(TW,TH)*0.045))**2)*0.5
    l=(ring*edge+gl*glow)[...,None]
    a=np.clip(a*(1-l)+np.array([255.,252.,246.])*l,0,255)
    spec=np.clip((yy+xx*0.62)/(TH*0.55),0,1)
    a=np.clip(a+255*(0.085*(1-spec))[...,None],0,255)
    return Image.fromarray(a.astype(np.uint8))

best=None
for scale in (0.4,0.5):
    for radius in (14,18,22,26,30):
        for veil in (0.62,0.70,0.78):
            p=Image.fromarray(np.asarray(bake(scale,radius,0,veil)).astype(np.uint8))
            a=np.asarray(p).astype(np.float32)
            r=hf(a)/max(rawhf,1e-6)
            L=Lmean(a)
            tr=1.0-((L-gL)/max(1e-6,(255.0+ - gL)))  # veil alpha -> tr
            alpha=(L-gL)/max(1e-6,(255.0-gL))
            edgeL=float((0.2126*a[0:2,:,0]+0.7152*a[0:2,:,1]+0.0722*a[0:2,:,2]).mean())-float((0.2126*a[30:60,:,0]+0.7152*a[30:60,:,1]+0.0722*a[30:60,:,2]).mean())
            ok=(r<=0.35 and edgeL>=18 and 0.58<=alpha<=0.82)
            print("scale=%.1f r=%2d veil=%.2f -> hfRatio=%.3f edgeLift=%+.1f L=%.1f alpha_veil=%.3f tr=%.3f %s" % (
              scale,radius,veil,r,edgeL,L,alpha,1-alpha,"PASS" if ok else "fail"))
            score=abs(r-0.28)+abs(alpha-0.74)*2
            if ok and (best is None or score<best[0]): best=(score,scale,radius,veil,r,edgeL,L,alpha)

print("BEST",best)
if best:
    score,scale,radius,veil,r,edgeL,L,alpha=best
    p=bake(scale,radius,0,veil)
    p.save(P.join(OUT,"glass-panel-1200x800.png"),optimize=True)
    p.resize((TW*2,TH*2),Image.LANCZOS).save(P.join(OUT,"glass-panel-1200x800@2x.png"),optimize=True)
    a=np.asarray(p).astype(np.float32)
    # text-free strips: inside padding (top 8..26 rows, x 60..1140) vs ground outside (same photo, dark)
    gi=np.asarray(ground).astype(np.float32)
    print("VERIFY baked:")
    print("  hf_in=%.2f hf_backdrop=%.2f ratio=%.3f" % (hf(a),rawhf,hf(a)/max(rawhf,1e-6)))
    print("  edgeLift=%+.1f  L_in=%.1f L_out=%.1f  alpha_veil=%.3f tr=%.3f" % (
        edgeL, L, gL, (L-gL)/(255.0-gL), 1-(L-gL)/(255.0-gL)))
    print("  file bytes: %d  @2x %d" % (P.getsize(P.join(OUT,"glass-panel-1200x800.png")),
                                        P.getsize(P.join(OUT,"glass-panel-1200x800@2x.png"))))
    # contrast of v20 ink on the panel
    def Y(h):
        h=h.lstrip("#"); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
        f=lambda v: v/12.92 if v<=0.03928 else ((v+0.055)/1.055)**2.4
        return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2])
    def cr(x,y):
        la,lb=Y(x),Y(y); hi,lo=max(la,lb),min(la,lb); return (hi+0.05)/(lo+0.05)
    Lr=a[...,0];Lg=a[...,1];Lb=a[...,2]
    Lm=(0.2126*Lr+0.7152*Lg+0.0722*Lb)
    p10="#%02X%02X%02X"%tuple(int(round(v)) for v in np.percentile(a,10,axis=(0,1)))
    p90="#%02X%02X%02X"%tuple(int(round(v)) for v in np.percentile(a,90,axis=(0,1)))
    print("  panel p10=%s p50=%s p90=%s" % (p10,"#%02X%02X%02X"%tuple(int(round(v)) for v in np.percentile(a,50,axis=(0,1))),p90))
    print("  CR ink #1E1B15 on p10=%s -> %.2f ; on p90=%s -> %.2f" % (p10,cr("#1E1B15",p10),p90,cr("#1E1B15",p90)))
    print("  RECIPE: scale=%.1f radius=%.1f veil_white=%.2f edge=0.72 glow=0.18 spec=0.085 export=1200x800+@2x" % (scale,radius,veil))

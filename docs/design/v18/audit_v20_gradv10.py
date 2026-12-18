# -*- coding: utf-8 -*-
"""Render html-v10 pages and measure gradient/luminance; then bake a glass panel and verify formula."""
import io, os, glob, json, math, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT=P.dirname(P.abspath(__file__))
V10=P.normpath(P.join(ROOT,"..","html-v10"))
TMP=P.join(ROOT,"audit","_v10shots")
os.makedirs(TMP,exist_ok=True)
os.makedirs(P.join(ROOT,"audit","bake"),exist_ok=True)

try:
    from playwright.sync_api import sync_playwright
    have_pw=True
except Exception:
    have_pw=False

pages=sorted(glob.glob(P.join(V10,"[0-9]*.html")))
if have_pw:
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        for f in pages:
            nm=P.splitext(P.basename(f))[0]
            try:
                pg=b.new_page(viewport={"width":1440,"height":900}, device_scale_factor=1)
                pg.goto("file:///"+f.replace("\\","/"))
                pg.wait_for_timeout(400)
                pg.screenshot(path=P.join(TMP,nm+".png"), clip={"x":0,"y":0,"width":1440,"height":900})
                pg.close()
            except Exception as e:
                print("ERR",nm,str(e)[:80])
        b.close()

def hue_span_arc(a):
    r,g,b=a[...,0]/255.,a[...,1]/255.,a[...,2]/255.
    mx=a.max(2)/255.; mn=a.min(2)/255.; d=mx-mn
    s=np.where(mx>0, d/np.maximum(mx,1e-6),0)
    m=s>0.10
    if m.sum()<500: return 0.0,0
    rr,gg,bb=r[m],g[m],b[m]; mxm=mx[m]; dm=d[m]
    h=np.zeros_like(mxm)
    i=(mxm==rr); h[i]=((gg[i]-bb[i])/np.maximum(dm[i],1e-6))%6
    i=(mxm==gg)&(mxm!=rr); h[i]=((bb[i]-rr[i])/np.maximum(dm[i],1e-6))+2
    i=(mxm==bb)&(mxm!=rr)&(mxm!=gg); h[i]=((rr[i]-gg[i])/np.maximum(dm[i],1e-6))+4
    h=(h*60).ravel()
    hist=np.bincount((h//10).astype(int),minlength=36).astype(np.float64)
    tot=hist.sum()
    if tot==0: return 0.0,int(m.sum())
    best=(0,0)
    for i in range(36):
        cnt=0
        for k in range(36):
            if hist[(i+k)%36]<tot*0.005: break
            cnt+=hist[(i+k)%36]
        if cnt>best[0]: best=(cnt,i)
    return float(best[0]/tot*360.0), int(m.sum())

def grad_area(im, W=360):
    g=im.convert("L")
    a=np.asarray(g.resize((W,int(W*im.size[1]/im.size[0])), Image.LANCZOS)).astype(np.float32)
    sm=np.asarray(g.resize((W,int(W*im.size[1]/im.size[0])), Image.LANCZOS).filter(ImageFilter.GaussianBlur(9))).astype(np.float32)
    gy,gx=np.gradient(sm)
    mag=np.hypot(gx,gy)
    return float(((mag>0.55)&(mag<5.0)).mean()*100)

def lum_span(im,W=360):
    a=np.asarray(im.convert("L").resize((W,int(W*im.size[1]/im.size[0])), Image.LANCZOS)).astype(np.float32)
    return float(np.percentile(a,95)-np.percentile(a,5))

v10m={}
for f in sorted(glob.glob(P.join(TMP,"*.png"))):
    nm=P.basename(f)[:-4]
    im=Image.open(f).convert("RGB")
    hs,n=hue_span_arc(np.asarray(im).astype(np.float32))
    v10m[nm]=dict(hue=round(hs,1), huepix=n, grad=round(grad_area(im),1), lum=round(lum_span(im),1))

v18m={}
for f in sorted(glob.glob(P.join(ROOT,"shots","[0-9]*.png"))):
    nm=P.basename(f)[:-4]
    im=Image.open(f).convert("RGB")
    if im.size!=(1440,900): im=im.crop((0,0,1440,900))
    hs,n=hue_span_arc(np.asarray(im).astype(np.float32))
    v18m[nm]=dict(hue=round(hs,1), huepix=n, grad=round(grad_area(im),1), lum=round(lum_span(im),1))

PAGE_PAIRS=[("v18:00-cover","v10:01-landing"),("v18:01-landing","v10:01-landing"),
 ("v18:02-today","v10:02-today"),("v18:03-trend","v10:04-trend"),
 ("v18:04-evidence","v10:05-evidence"),("v18:05-ai","v10:06-ai"),
 ("v18:07-mobile","v10:07-mobile"),("v18:08-switch","v10:09-switch"),
 ("v18:11-train","v10:11-games"),("v18:12-flanker","v10:12-flanker"),
 ("v18:13-nback","v10:13-nback"),("v18:14-settle","v10:03-settlement"),
 ("v18:15-effects","v10:18-interaction")]
out=["== GRADIENT vs html-v10 (same position) =="]
out.append("%-18s %-18s %6s %6s %7s %7s %6s %6s" % ("v18","v10","hue18","hue10","grad18%","grad10%","Lsp18","Lsp10"))
for a,b in PAGE_PAIRS:
    na=a.split(":")[1]; nb=b.split(":")[1]
    A=v18m.get(na); B=v10m.get(nb)
    if not A or not B: 
        out.append("%-18s %-18s  MISSING" % (a,b)); continue
    out.append("%-18s %-18s %6.1f %6.1f %7.1f %7.1f %6.1f %6.1f" % (a,b,A["hue"],B["hue"],A["grad"],B["grad"],A["lum"],B["lum"]))
def agg(d):
    ks=[k for k in d if k[0].isdigit()]
    return dict(hue=float(np.median([d[k]["hue"] for k in ks])),
                grad=float(np.mean([d[k]["grad"] for k in ks])),
                lum=float(np.mean([d[k]["lum"] for k in ks])), n=len(ks))
a18,a10=agg(v18m),agg(v10m)
out.append("")
out.append("  mean hue span   v18=%.1f deg  v10=%.1f deg   (delta %+.1f)" % (a18["hue"],a10["hue"],a18["hue"]-a10["hue"]))
out.append("  mean grad area  v18=%.1f%%      v10=%.1f%%       (delta %+.1f pp)" % (a18["grad"],a10["grad"],a18["grad"]-a10["grad"]))
out.append("  mean L span     v18=%.1f        v10=%.1f         (delta %+.1f)" % (a18["lum"],a10["lum"],a18["lum"]-a10["lum"]))

# ---- BAKE RECIPE 2: prove it with PIL
out.append("")
out.append("== BAKED GLASS PANEL (PIL recipe, measured) ==")
plate=P.join(ROOT,"assets","blur","blur-glass-1.jpg")
src=P.join(ROOT,"assets","plate","plate-glass-1.jpg")
cand=[p for p in [src,plate] if P.exists(p)]
base=Image.open(cand[0]).convert("RGB")
W,H=base.size
out.append("  source: %s  %dx%d" % (P.basename(cand[0]),W,H))
TW,TH=1200,800
sc=0.5
small=base.resize((int(W*sc),int(H*sc)), Image.LANCZOS)
blur=small.filter(ImageFilter.GaussianBlur(radius=18*sc))
up=blur.resize((TW,TH), Image.BICUBIC)
arr=np.asarray(up).astype(np.float32)
# brightness lift +6% (screen-ish), edge brightening, contrast 1.03
arr=arr*1.06+6.0
arr=np.clip(arr,0,255)
# vinyl: warm tint + desat 4% + specular top band
a2=arr.copy()
L=(0.2126*a2[...,0]+0.7152*a2[...,1]+0.0722*a2[...,2])[...,None]
a2=a2+(L-a2)*0.06
tint=np.array([255.,247.,236.])
a2=a2*0.93+tint*0.07
# edge: 1px inner white line at .72, 28px inner glow
ed=np.zeros((TH,TW),np.float32)
k=min(TW,TH)
yy,xx=np.mgrid[0:TH,0:TW]
d=np.minimum.reduce([xx,yy,TW-1-xx,TH-1-yy]).astype(np.float32)
ring=np.exp(-((d-0.6)**2)/(2*0.9**2))
glow=np.exp(-(d/(k*0.045))**2)*0.5
lift=(ring*0.72+glow*0.18)[...,None]
a2=np.clip(a2*(1-lift)+np.array([255.,252.,246.])*lift,0,255)
# top specular band 148deg
grad=np.zeros((TH,TW,1),np.float32)
tt=np.clip((yy+xx*0.62)/(TH*0.55),0,1)
grad=(0.10*(1-tt))
a2=np.clip(a2+255*grad[...,None],0,255)
panel=Image.fromarray(a2.astype(np.uint8))
pp=P.join(ROOT,"audit","bake","glass-panel-1200x800.png")
panel.save(pp,optimize=True)
# also 2x export
panel.resize((TW*2,TH*2), Image.LANCZOS).save(pp.replace(".png","@2x.png"),optimize=True)

# verify formula on the baked panel vs the blurred source (no lift)
raw=np.asarray(up).astype(np.float32)
fin=np.asarray(panel).astype(np.float32)
def hf(x):
    g=Image.fromarray(x.astype(np.uint8)).convert("L")
    b=g.filter(ImageFilter.GaussianBlur(3))
    return float(np.abs(np.asarray(g,np.float32)-np.asarray(b,np.float32)).mean())
Lr=0.2126*fin[...,0]+0.7152*fin[...,1]+0.0722*fin[...,2]
L0=0.2126*raw[...,0]+0.7152*raw[...,1]+0.0722*raw[...,2]
edge=float(np.mean(Lr[0:2,:].mean())-np.mean(L0[0:2,:].mean()))
inner=float(np.mean(Lr[40:60,200:1000].mean())-L0[40:60,200:1000].mean())
out.append("  fsize %d bytes  @2x %d bytes" % (P.getsize(pp), P.getsize(pp.replace(".png","@2x.png"))))
out.append("  hf-energy after blur18*0.5 -> upsample: %.2f  (source %.2f)" % (hf(raw), hf(np.asarray(base).astype(np.float32))))
out.append("  mean L lift: edge2rows %+.1f   inner %+.1f" % (edge, inner))
out.append("  transmission proxy (mean L panel / source): %.3f" % (float(Lr.mean()/max(1e-6,(0.2126*base.getpixel((W//2,H//2))[0]+0.7152*base.getpixel((W//2,H//2))[1]+0.0722*base.getpixel((W//2,H//2))[2])))))
out.append("  output: audit/bake/glass-panel-1200x800.png (+@2x)")

# ---- v20 contrast math
out.append("")
out.append("== v20 CONTRAST MATH (WCAG 2.1) ==")
def Y(h):
    h=h.lstrip("#"); r,g,b=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda c: c/12.92 if c<=0.03928 else ((c+0.055)/1.055)**2.4
    return 0.2126*f(r)+0.7152*f(g)+0.0722*f(b)
def cr(a,b):
    la,lb=Y(a),Y(b); hi,lo=max(la,lb),min(la,lb)
    return (hi+0.05)/(lo+0.05)
def blend(fg,bg,alpha):
    fg=fg.lstrip("#"); bg=bg.lstrip("#")
    f=lambda h:[int(h[i:i+2],16) for i in (0,2,4)]
    a,b=f(fg),f(bg)
    return "#%02X%02X%02X" % tuple(int(round(b[i]+(a[i]-b[i])*alpha)) for i in range(3))
BG=["#0E0C0A","#141110","#1A1512","#201915"]
TXT=["#F6F2E9","#FBF7EF","#E8DFCC","#C9BFAC"]
out.append("  dark ground x warm text (target >=7.0 for 15px body):")
for bg in BG:
    row=[]
    for t in TXT:
        row.append("%s/%s=%.2f" % (bg,t,cr(t,bg)))
    out.append("    "+"  ".join(row))
out.append("  alpha-blended body text on #141110 (15px needs >=4.5, 13px needs >=4.5 too):")
for a in [0.62,0.70,0.76,0.82,0.92,1.0]:
    c=blend("#F6F2E9","#141110",a)
    out.append("    alpha %.2f -> %s  CR=%.2f" % (a,c,cr(c,"#141110")))
out.append("  text ON glass: glass over photo, effective bg = photo * transmission + panel")
for tr in [0.18,0.24,0.30,0.36,0.42]:
    for photoL in ["#1E1A16","#3A2E22","#5A4632"]:
        eff=blend(photoL,"#F3EADA",1-tr*2.2 if tr<0.46 else 0)
        # approx: panel contributes (1-tr_eff)
        pass
for tr in [0.18,0.24,0.30,0.36,0.42]:
    for photoL in ["#1E1A16","#3A2E22","#5A4632"]:
        # panel white-ish at 255,247,236 with weight (1-tr), photo with tr
        r=int(round(255*(1-tr)))+int(int(photoL[1:3],16)*tr)
        g=int(round(247*(1-tr)))+int(int(photoL[3:5],16)*tr)
        b=int(round(236*(1-tr)))+int(int(photoL[5:7],16)*tr)
        eff="#%02X%02X%02X"%(min(r,255),min(g,255),min(b,255))
        out.append("    tr=%.2f photo=%s -> glass=%s  CR(text #1E1B15)=%.2f  CR(text #FBF7EF)=%.2f" % (
            tr,photoL,eff,cr("#1E1B15",eff),cr("#FBF7EF",eff)))
out.append("  vertical serif 176px on 900px height: 176*0.95*5 chars = %.0f px" % (176*0.95*5))
out.append("  band count/layout: 1440/18deg -> band period p=120px gives %.1f bands across 900px height" % (900/120.0))
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_grad_v10_glass.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

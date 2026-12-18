# -*- coding: utf-8 -*-
"""Final numbers: visible-gradient count & area share; glass formula check on v18 + baked recipe;
v20 band-over-text contrast; vertical-type grid cost."""
import io, os, json, glob, math, os.path as P
import numpy as np
from PIL import Image, ImageFilter

ROOT=P.dirname(P.abspath(__file__))
G=json.load(io.open(P.join(ROOT,"audit","v20_gradstops.json"),encoding="utf-8"))
out=[]

def vis(hue,Lspan,area):
    """perceptible gradient: luminance step >=24/255 OR hue arc >=12deg, over >=6% of screen"""
    return (Lspan>=24.0 or hue>=12.0) and area>=6.0

for tag in ("v18","v10"):
    out.append("== VISIBLE GRADIENT COUNT: %s ==" % tag)
    out.append("%-13s %4s %4s %6s %6s %6s %6s %6s" % ("page","decl","vis","medArea","maxArea","medHue","maxHue","medLsp"))
    T=[0,0]
    for k in sorted(G):
        if not k.startswith(tag+":"): continue
        page=k.split(":",1)[1]; recs=G[k]
        dec=len(recs)
        areas=[r["area"] for r in recs] or [0]
        v=sum(1 for r in recs if vis(r["hue"],r["Lspan"],r["area"]))
        hue=[r["hue"] for r in recs] or [0]; Ls=[r["Lspan"] for r in recs] or [0]
        T[0]+=dec; T[1]+=v
        out.append("%-13s %4d %4d %6.1f %6.1f %6.1f %6.1f %6.1f" % (
          page,dec,v,float(np.median(areas)),max(areas),
          float(np.median(hue)),max(hue),float(np.median(Ls))))
    out.append("  TOTAL decl=%d visible=%d (%.0f%%)" % (T[0],T[1],100.0*T[1]/max(1,T[0])))
    out.append("")

# ---- glass formula check: measure each candidate & the baked panel
def block(im, box):
    a=np.asarray(im.convert("RGB").crop(box)).astype(np.float32)
    return a
def hf(a):
    g=Image.fromarray(a.astype(np.uint8)).convert("L")
    b=g.filter(ImageFilter.GaussianBlur(2.5))
    return float(np.abs(np.asarray(g,np.float32)-np.asarray(b,np.float32)).mean())
def Lmean(a):
    return float((0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]).mean())

out.append("== GLASS FORMULA CHECK (decidable) ==")
out.append("  F = (hf_in/hf_out <= 0.35) AND (edgeLift >= 18 L) AND (0.5 <= border_px <= 1.5) AND (0.18 <= alpha_white <= 0.42)")
CAND=[("05-ai","shots/05-ai.png",(1030,690,1376,772),"a.btn backdrop-filter 8px"),
      ("08-switch","shots/08-switch.png",(596,470,680,554),"k.key backdrop-filter 6px"),
      ("02-today","shots/02-today.png",(56,66,1184,886),".leaf paper block (no glass)"),
      ("14-settle","shots/14-settle.png",(830,600,1360,860),".chart-panel dark")]
for nm,f,box,desc in CAND:
    p=P.join(ROOT,f)
    if not P.exists(p): continue
    im=Image.open(p).convert("RGB")
    a=block(im,box)
    x0,y0,x1,y1=box
    outw=block(im,(max(0,x0-160),y0,max(0,x0-8),y1))
    hi=hf(a); ho=hf(outw) if outw.size>100 else 0.0
    Lp=a.mean(axis=(0,1)); L=0.2126*Lp[0]+0.7152*Lp[1]+0.0722*Lp[2]
    edge=float((0.2126*a[0:2,:,0]+0.7152*a[0:2,:,1]+0.0722*a[0:2,:,2]).mean())-float((0.2126*a[8:20,:,0]+0.7152*a[8:20,:,1]+0.0722*a[8:20,:,2]).mean())
    ratio=hi/max(ho,1e-6)
    out.append("  %-9s %-30s hfIn/hfOut=%5.2f edgeLift=%+5.1f bandpass=%s" % (
      nm,desc,ratio,edge,"PASS" if (ratio<=0.35 and edge>=18) else "FAIL"))

baked=P.join(ROOT,"audit","bake","glass-panel-1200x800.png")
if P.exists(baked):
    a=np.asarray(Image.open(baked).convert("RGB")).astype(np.float32)
    g=Image.open(baked).convert("L")
    Lp=a.mean(axis=(0,1)); L=0.2126*Lp[0]+0.7152*Lp[1]+0.0722*Lp[2]
    edge=float((0.2126*a[0:2,:,0]+0.7152*a[0:2,:,1]+0.0722*a[0:2,:,2]).mean())-float((0.2126*a[20:60,:,0]+0.7152*a[20:60,:,1]+0.0722*a[20:60,:,2]).mean())
    inner=float((0.2126*a[400:420,400:800,0]+0.7152*a[400:420,400:800,1]+0.0722*a[400:420,400:800,2]).mean())
    hfv=hf(a)
    src=Image.open(P.join(ROOT,"assets","plate","plate-glass-1.jpg")).convert("RGB").resize((1200,800),Image.LANCZOS)
    hfs=hf(np.asarray(src).astype(np.float32))
    out.append("  BAKED     1200x800 recipe                    hf=%.2f (src %.2f, ratio %.3f) edgeLift=%+.1f innerL=%.1f T_src=%.2f" % (
      hfv,hfs,hfv/max(hfs,1e-6),edge,inner,inner/max(1e-6,Lmean(np.asarray(src).astype(np.float32)))))

# ---- v20 band-over-text contrast
out.append("")
out.append("== v20 READABILITY: 18deg band crossing body text ==")
def Y(h):
    h=h.lstrip("#"); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    f=lambda v: v/12.92 if v<=0.03928 else ((v+0.055)/1.055)**2.4
    return 0.2126*f(c[0])+0.7152*f(c[1])+0.0722*f(c[2])
def cr(a,b):
    la,lb=Y(a),Y(b); hi,lo=max(la,lb),min(la,lb); return (hi+0.05)/(lo+0.05)
def addL(h,d):
    h=h.lstrip("#"); c=[int(h[i:i+2],16) for i in (0,2,4)]
    f=lambda v: v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4
    inv=lambda y: 12.92*y if y<=0.0031308 else 1.055*y**(1/2.4)-0.055
    lin=[f(v/255) for v in c]; L=0.2126*lin[0]+0.7152*lin[1]+0.0722*lin[2]
    T=L+d/255.0
    k=inv(max(T,0))
    # scale channels to new luminance
    s=(k/max(inv(L),1e-6))
    rgb=[max(0,min(255,int(round(v*s)))) for v in c]
    return "#%02X%02X%02X"%tuple(rgb)
for ground in ["#0E0C0A","#141110","#1A1512"]:
    for lift in [6,10,14,20]:
        bg=addL(ground,lift)
        out.append("  ground %s + band %2d L -> %s | body #E8DFCC CR=%5.2f  ink4 #C9BFAC CR=%4.2f  heading #FBF7EF CR=%5.2f" % (
          ground,lift,bg,cr("#E8DFCC",bg),cr("#C9BFAC",bg),cr("#FBF7EF",bg)))
out.append("")
out.append("== v20 vertical display type grid cost ==")
for fs in [120,144,176]:
    col=fs*1.02
    out.append("  font %3dpx lh1.02 -> column width %.0fpx = %.1f x 78px cols; chars fitting 900px height = %d" % (
      fs,col,col/78.0,int(900/(fs*0.95))))
out.append("  12-col grid at 1440: 12*78+11*24=1200 content, margins (1440-1200)/2=120")
out.append("  18deg band: horizontal travel over 900px height = %.0fpx; bands n=6 -> period %.0fpx" % (900*math.tan(math.radians(18)),1440/6.0))
txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_final_numbers.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

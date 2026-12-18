# -*- coding: utf-8 -*-
"""Gradient census v2: parse declared stops from computed styles (authoritative), compute
hue span (circular arc excluding largest gap) and luminance span (0-255) per gradient;
area share excludes the page-base gradient (body/html or >=90% viewport)."""
import io, os, glob, json, re, os.path as P
import numpy as np
from playwright.sync_api import sync_playwright

ROOT=P.dirname(P.abspath(__file__))
TARGETS=[("v18",P.join(ROOT,"out")),("v10",P.normpath(P.join(ROOT,"..","html-v10")))]
W,H=1440,900

JS=r"""
() => {
  const out=[];
  for (const el of [...document.querySelectorAll('body *')]) {
    const s=getComputedStyle(el), bi=s.backgroundImage||'';
    if (!bi.includes('gradient')) continue;
    const r=el.getBoundingClientRect();
    if (r.width<20||r.height<12) continue;
    if (s.display==='none'||s.visibility==='hidden'||parseFloat(s.opacity)<0.05) continue;
    const isBase=(el.tagName==='HTML'||el.tagName==='BODY')&&(r.width*r.height>=0.9*window.innerWidth*window.innerHeight);
    out.push({tag:el.tagName, cls:(el.className||'').toString().slice(0,40),
      x:r.x,y:r.y,w:r.width,h:r.height, isBase,
      kind:/radial-gradient/.test(bi)?'radial':(/conic-gradient/.test(bi)?'conic':'linear'),
      stops:bi, ngrad:(bi.match(/gradient/g)||[]).length,
      bf:s.backdropFilter||s.webkitBackdropFilter||'none'});
  }
  return {items:out, bodyBg:getComputedStyle(document.body).backgroundColor,
          htmlBg:getComputedStyle(document.documentElement).backgroundColor};
}
"""

def parse_colors(css):
    cols=[]
    for m in re.finditer(r"(#[0-9a-fA-F]{3,8})|rgba?\(([^)]+)\)", css):
        if m.group(1):
            h=m.group(1)[1:]
            if len(h)==3: h="".join(c*2 for c in h)
            if len(h)<6: continue
            r,g,b=int(h[0:2],16),int(h[2:4],16),int(h[4:6],16)
            a=int(h[6:8],16)/255 if len(h)>=8 else 1.0
        else:
            p=[x.strip() for x in m.group(2).split(",")]
            try:
                r,g,b=[float(p[i]) for i in range(3)]
                a=float(p[3]) if len(p)>3 else 1.0
                if r<=1.0 and g<=1.0 and b<=1.0: r,g,b=r*255,g*255,b*255
            except Exception: continue
        if a<0.06: continue
        cols.append(((r,g,b),a))
    return cols

def hsl(r,g,b):
    r,g,b=r/255.,g/255.,b/255.
    mx,mn=max(r,g,b),min(r,g,b); d=mx-mn
    L=(mx+mn)/2
    if d==0: return 0.0,0.0,L
    s=d/(1-abs(2*L-1)) if abs(2*L-1)>1e-6 else 0
    if mx==r: h=((g-b)/d)%6
    elif mx==g: h=(b-r)/d+2
    else: h=(r-g)/d+4
    return (h*60)%360, s, L

def hue_span(hs):
    if not hs: return 0.0
    hs=sorted(hs)
    if len(hs)==1: return 0.0
    gaps=[(hs[(i+1)%len(hs)]-hs[i])%360 for i in range(len(hs))]
    m=max(gaps)
    return float(360.0-m)   # arc that covers all hues, excluding largest empty gap

def lum255(rgb):
    f=lambda c: (c/255.0/12.92 if c/255.0<=0.03928 else (((c/255.0)+0.055)/1.055)**2.4)
    return 255*0.2126*f(rgb[0])+255*0.7152*f(rgb[1])+255*0.0722*f(rgb[2])

res={}
with sync_playwright() as pw:
    br=pw.chromium.launch()
    for tag,d in TARGETS:
        for f in sorted(glob.glob(P.join(d,"[0-9]*.html"))):
            nm=P.splitext(P.basename(f))[0]
            pg=br.new_page(viewport={"width":W,"height":H}, device_scale_factor=1)
            pg.goto("file:///"+f.replace("\\","/"))
            pg.wait_for_timeout(450)
            payload=pg.evaluate(JS)
            items=payload["items"]
            def _rgb(cs):
                m=re.findall(r"[\d.]+",cs or "")
                if len(m)>=3: return (float(m[0]),float(m[1]),float(m[2]))
                return (242.,236.,223.)
            bb=_rgb(payload["bodyBg"]); hb=_rgb(payload["htmlBg"])
            base_bg=bb if sum(bb)>20 else hb
            pg.close()
            recs=[]
            for it in items:
                cols=parse_colors(it["stops"])
                if not cols: continue
                hs=[]; Ls=[]
                for c,a in cols:
                    comp=tuple(base_bg[i]*(1-a)+c[i]*a for i in range(3))
                    h,sat,L=hsl(*comp)
                    if sat>=0.10: hs.append(h)
                    Ls.append(lum255(comp))
                recs.append(dict(isBase=it["isBase"],tag=it["tag"],cls=it["cls"],
                    kind=it["kind"],ngrad=it["ngrad"],nstops=len(cols),
                    area=round(min(it["w"],W)*min(it["h"],H)/(W*H)*100,1),
                    hue=round(hue_span(hs),1), Lspan=round((max(Ls)-min(Ls)) if len(Ls)>1 else 0.0,1),
                    sat=round(float(np.mean([hsl(*c[0])[1] for c in cols])),3),
                    bf=it["bf"]))
            res[tag+":"+nm]=recs
    br.close()

io.open(P.join(ROOT,"audit","v20_gradstops.json"),"w",encoding="utf-8").write(json.dumps(res,ensure_ascii=False,indent=1))

out=["== GRADIENT DECLARATIONS: stops -> hue span / luminance span (0-255) =="]
out.append("   instrument: computed background-image colors, hue span = 360 - largest circular gap;")
out.append("   L = WCAG relative luminance *255; area% excludes the page-base gradient")
for tag in ("v18","v10"):
    out.append("")
    out.append("---- %s ----" % tag)
    out.append("%-13s %4s %4s %5s %5s %6s %7s %7s %6s %6s" % (
      "page","grad","base","elem%%","stops","lin/ra","medHue","medL","medSat","maxArea"))
    A={k:[] for k in ("hue","L","sat","area","stops","n","elem")}
    for k,v in res.items():
        if not k.startswith(tag+":"): continue
        page=k.split(":",1)[1]
        elem=[r for r in v if not r["isBase"]]
        base=[r for r in v if r["isBase"]]
        if not v:
            out.append("%-13s %4d %4d %5.1f %5.0f %6s %7s %7s %6s %6s" % (page,0,0,0,0,"-","-","-","-","-"))
            continue
        hue=[r["hue"] for r in v]; L=[r["Lspan"] for r in v]; sat=[r["sat"] for r in v]
        st=[r["nstops"] for r in v]; ar=[r["area"] for r in elem] or [0]
        lin=sum(1 for r in v if r["kind"]=="linear"); rad=sum(1 for r in v if r["kind"]=="radial")
        A["hue"]+=hue; A["L"]+=L; A["sat"]+=sat; A["area"]+=ar; A["stops"]+=st
        A["n"].append(len(v)); A["elem"].append(sum(1 for r in elem))
        out.append("%-13s %4d %4d %5.1f %5.1f %6s %7.1f %7.1f %6.2f %6.1f" % (
          page,len(v),len(base),max(ar),np.mean(st),"%d/%d"%(lin,rad),
          np.median(hue),np.median(L),np.median(sat),max(ar)))
    out.append("  AGG pages=%d  gradTotal=%d  elemTotal=%d  medianGradPerPage=%.1f  medianHue=%.1f  meanHue=%.1f" % (
      len(A["n"]),sum(A["n"]),sum(A["elem"]),float(np.median(A["n"])),
      float(np.median(A["hue"])),float(np.mean(A["hue"]))))
    out.append("      medianLspan=%.1f meanLspan=%.1f  medianStops=%.1f  medianSat=%.3f  maxElemArea=%.1f%%" % (
      float(np.median(A["L"])),float(np.mean(A["L"])),float(np.median(A["stops"])),
      float(np.median(A["sat"])),max(A["area"]) if A["area"] else 0))
    # distribution buckets
    lo=sum(1 for x in A["hue"] if x<=6); mid=sum(1 for x in A["hue"] if 6<x<=40); hi=sum(1 for x in A["hue"] if x>40)
    out.append("      hue-span buckets: <=6deg %d (%.0f%%) | 6-40deg %d | >40deg %d" % (
      lo,100.0*lo/max(1,len(A["hue"])),mid,hi))
    out.append("      L-span buckets: <40 %d | 40-120 %d | >120 %d" % (
      sum(1 for x in A["L"] if x<40),sum(1 for x in A["L"] if 40<=x<=120),sum(1 for x in A["L"] if x>120)))

txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_gradstops.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

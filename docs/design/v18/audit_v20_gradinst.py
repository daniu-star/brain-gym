# -*- coding: utf-8 -*-
"""Per-gradient-instance measurement: bbox from DOM, hue span + luminance span + area share from pixels.
Works on v18/out and html-v10, using playwright to locate gradient elements then PIL on the rect."""
import io, os, glob, json, os.path as P
import numpy as np
from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

ROOT=P.dirname(P.abspath(__file__))
TARGETS=[("v18",P.join(ROOT,"out")),("v10",P.normpath(P.join(ROOT,"..","html-v10")))]
W,H=1440,900

JS=r"""
() => {
  const out=[];
  const all=[...document.querySelectorAll('body *')];
  for (const el of all) {
    const s=getComputedStyle(el);
    const bi=s.backgroundImage||'';
    if (!bi.includes('gradient')) continue;
    const r=el.getBoundingClientRect();
    if (r.width<30||r.height<16) continue;
    if (s.display==='none'||s.visibility==='hidden'||parseFloat(s.opacity)<0.05) continue;
    out.push({x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),
              kind:/radial-gradient/.test(bi)?'radial':(/conic-gradient/.test(bi)?'conic':'linear'),
              n:(bi.match(/gradient/g)||[]).length, css:bi.slice(0,220)});
  }
  return {items:out, w:document.documentElement.clientWidth, h:document.documentElement.clientHeight,
          bg:getComputedStyle(document.body).backgroundColor};
}
"""

def hue_span(a):
    a=a.astype(np.float32)
    r,g,b=a[...,0]/255.,a[...,1]/255.,a[...,2]/255.
    mx=a.max(2)/255.; mn=a.min(2)/255.; d=mx-mn
    s=np.where(mx>0,d/np.maximum(mx,1e-6),0)
    m=s>0.10
    if m.sum()<40: return 0.0,0.0
    rr,gg,bb=r[m],g[m],b[m]; mxm=mx[m]; dm=d[m]
    h=np.zeros_like(mxm)
    i=(mxm==rr); h[i]=((gg[i]-bb[i])/np.maximum(dm[i],1e-6))%6
    i=(mxm==gg)&(mxm!=rr); h[i]=((bb[i]-rr[i])/np.maximum(dm[i],1e-6))+2
    i=(mxm==bb)&(mxm!=rr)&(mxm!=gg); h[i]=((rr[i]-gg[i])/np.maximum(dm[i],1e-6))+4
    h=(h*60).ravel()%360
    hist=np.bincount((h//10).astype(int),minlength=36).astype(np.float64)
    tot=hist.sum()
    if tot==0: return 0.0,0.0
    best=(0,0)
    for i in range(36):
        cnt=0
        for k in range(36):
            c=hist[(i+k)%36]
            if c<tot*0.004: break
            cnt+=c
        if cnt>best[0]: best=(cnt,i)
    # saturation-weighted mean chroma as secondary
    return float(best[0]/tot*360.0), float(s[m].mean())

def lum_span(a):
    L=0.2126*a[...,0]+0.7152*a[...,1]+0.0722*a[...,2]
    return float(np.percentile(L,95)-np.percentile(L,5)), float(np.median(L))

res={}
with sync_playwright() as pw:
    br=pw.chromium.launch()
    for tag,d in TARGETS:
        pages=sorted(glob.glob(P.join(d,"[0-9]*.html")))
        for f in pages:
            nm=P.splitext(P.basename(f))[0]
            try:
                pg=br.new_page(viewport={"width":W,"height":H}, device_scale_factor=1)
                pg.goto("file:///"+f.replace("\\","/"))
                pg.wait_for_timeout(500)
                info=pg.evaluate(JS)
                shot=P.join(ROOT,"audit","_gshots",tag+"_"+nm+".png")
                os.makedirs(P.dirname(shot),exist_ok=True)
                pg.screenshot(path=shot)
                pg.close()
            except Exception as e:
                res[tag+":"+nm]={"error":str(e)[:120]}; continue
            im=Image.open(shot).convert("RGB")
            imgs=np.asarray(im).astype(np.float32)
            recs=[]
            for it in info["items"]:
                x,y=max(0,it["x"]),max(0,it["y"])
                x2,y2=min(W,it["x"]+it["w"]),min(H,it["y"]+it["h"])
                if x2-x<28 or y2-y<14: continue
                a=imgs[y:y2,x:x2]
                # kill text/edges: only low-frequency colour ramps survive
                aa=Image.fromarray(a.astype(np.uint8)).filter(
                    ImageFilter.GaussianBlur(max(6.0, min(x2-x,y2-y)/9.0)))
                a=np.asarray(aa).astype(np.float32)
                hs,sm=hue_span(a)
                ls,lm=lum_span(a)
                recs.append(dict(kind=it["kind"],n=it["n"],w=it["w"],h=it["h"],
                                 area=round((x2-x)*(y2-y)/(W*H)*100,2),
                                 hue=round(hs,1),sat=round(sm,3),Lspan=round(ls,1),Lmed=round(lm,1)))
            tot=sum(r["area"] for r in recs)
            res[tag+":"+nm]=dict(items=recs,n=len(recs),areaUnion=round(min(tot,100),1),
                                page=nm)
    br.close()
io.open(P.join(ROOT,"audit","v20_gradinst.json"),"w",encoding="utf-8").write(json.dumps(res,ensure_ascii=False,indent=1))

out=["== PER-INSTANCE GRADIENT CENSUS (bbox from DOM, hue/L from pixels) =="]
for tag in ("v18","v10"):
    out.append("")
    out.append("---- %s ----" % tag)
    out.append("%-13s %3s %3s %3s %6s %6s %6s %6s %6s %6s %6s" % ("page","n","lin","rad","uniArea","maxHue","medHue","maxLsp","medLsp","medSat","maxArea"))
    allhue=[]; allL=[]; allarea=[]; allsat=[]
    for k,v in res.items():
        if not k.startswith(tag+":"): continue
        if "error" in v: out.append("%-13s ERROR"%v.get("page",k)); continue
        it=v["items"]
        lin=sum(1 for r in it if r["kind"]=="linear"); rad=sum(1 for r in it if r["kind"]=="radial")
        hue=[r["hue"] for r in it]; Ls=[r["Lspan"] for r in it]; ar=[r["area"] for r in it]
        sat=[r["sat"] for r in it]
        allhue+=hue; allL+=Ls; allarea+=ar; allsat+=sat
        out.append("%-13s %3d %3d %3d %6.1f %6.1f %6.1f %6.1f %6.1f %6.3f %6.2f" % (
          v["page"],v["n"],lin,rad,v["areaUnion"],
          max(hue) if hue else 0, float(np.median(hue)) if hue else 0,
          max(Ls) if Ls else 0, float(np.median(Ls)) if Ls else 0,
          float(np.median(sat)) if sat else 0, max(ar) if ar else 0))
    out.append("  AGG n=%d  medianHue=%.1f  meanHue=%.1f  medianLspan=%.1f  meanLspan=%.1f  medianArea%%=%.2f  medianSat=%.3f" % (
      len(allhue), float(np.median(allhue)), float(np.mean(allhue)),
      float(np.median(allL)), float(np.mean(allL)), float(np.median(allarea)), float(np.median(allsat)))) 

txt="\n".join(out)
io.open(P.join(ROOT,"audit","v20_gradinst.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

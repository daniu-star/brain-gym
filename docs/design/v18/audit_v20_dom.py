# -*- coding: utf-8 -*-
"""v20 DOM audit via Chromium: computed typography / radius / gradient / AI-tell counters."""
import io, os, glob, json, os.path as P
from playwright.sync_api import sync_playwright

ROOT=P.dirname(P.abspath(__file__))
OUT=P.join(ROOT,"out")
V10=P.join(ROOT,"..","html-v10")

JS = r"""
() => {
  const vis = el => {
    const s = getComputedStyle(el), r = el.getBoundingClientRect();
    if (s.display==='none'||s.visibility==='hidden'||parseFloat(s.opacity)===0) return false;
    if (r.width<2||r.height<2) return false;
    return true;
  };
  const all = [...document.querySelectorAll('body *')].filter(vis);
  const fs={}, rad={}, grad={}, lh={};
  let gradEl=0, gradLin=0, gradRad=0, backdrop=0, radEl=0, vertical=0;
  let textCount=0;
  const eyebrows=[], shortTitles=[], threeLine=[];
  let maxDepth=0;
  for (const el of all) {
    const s=getComputedStyle(el);
    const t=(el.textContent||'').trim();
    const own=[...el.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join('');
    if (own) {
      fs[s.fontSize]=(fs[s.fontSize]||0)+1; textCount++;
    }
    if (parseFloat(s.borderTopLeftRadius)>0) {
      rad[s.borderTopLeftRadius]=(rad[s.borderTopLeftRadius]||0)+1; radEl++;
    }
    const bi=s.backgroundImage;
    if (bi && bi.includes('gradient')) {
      gradEl++;
      const lin=(bi.match(/linear-gradient/g)||[]).length;
      const rd=(bi.match(/radial-gradient/g)||[]).length;
      gradLin+=lin; gradRad+=rd;
      grad[bi.slice(0,140)]=1;
    }
    if ((s.backdropFilter&&s.backdropFilter!=='none')||(s.webkitBackdropFilter&&s.webkitBackdropFilter!=='none')) backdrop++;
    if (s.writingMode && s.writingMode.startsWith('vertical')) vertical++;
    // eyebrow: small caps label, letter-spacing >= .08em, font-size <= 13px, latin-dominant
    if (own && parseFloat(s.fontSize)<=13.5 && parseFloat(s.letterSpacing)>=0.9 &&
        (s.textTransform==='uppercase'||/[A-Za-z]/.test(own))) {
      eyebrows.push({t:own.slice(0,46), fs:s.fontSize, ls:s.letterSpacing, col:s.color});
    }
    // short title ending with a full stop
    if (own && /。$/.test(own) && own.length<=26) shortTitles.push(own);
  }
  // equal-size sibling grids
  let gridGroups=0, gridCards=0;
  for (const el of all) {
    const ch=[...el.children].filter(vis);
    if (ch.length<3) continue;
    const rs=ch.map(c=>{const r=c.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)];});
    const w=rs[0][0], h=rs[0][1];
    if (w<40||h<40) continue;
    const same=rs.filter(r=>Math.abs(r[0]-w)<=2&&Math.abs(r[1]-h)<=2).length;
    if (same>=3 && same>=rs.length*0.8) { gridGroups++; gridCards+=same; }
  }
  // data card always three lines: card with exactly 3 text rows
  let card3=0, cardN=0;
  for (const el of all) {
    const ch=[...el.children].filter(vis);
    if (ch.length>=2 && ch.length<=4) {
      const hasNum=ch.some(c=>{const s=getComputedStyle(c);return parseFloat(s.fontSize)>=30 && /^[\d.,%+\-–]+$/.test((c.textContent||'').trim());});
      if (hasNum) { cardN++; if (ch.length===3) card3++; }
    }
  }
  const body=getComputedStyle(document.body);
  return {
    w:document.documentElement.clientWidth, h:document.documentElement.clientHeight,
    fsAll:fs, radAll:rad, gradEl, gradLin, gradRad, gradUniq:Object.keys(grad).length,
    backdrop, radEl, vertical, textCount, eyebrows, shortTitles, gridGroups, gridCards,
    card3, cardN, bg:body.backgroundColor, color:body.color, ff:body.fontFamily,
    imgs:[...document.images].filter(vis).length,
    noPhoto: [...document.images].filter(vis).every(i=>i.getBoundingClientRect().width<200)
  };
}
"""

def run(pages, tag):
    res={}
    with sync_playwright() as pw:
        b=pw.chromium.launch()
        for f in pages:
            nm=P.splitext(P.basename(f))[0]
            try:
                pg=b.new_page(viewport={"width":1440,"height":900}, device_scale_factor=1)
                pg.goto("file:///"+f.replace("\\","/"))
                pg.wait_for_timeout(600)
                d=pg.evaluate(JS)
                res[nm]=d
                pg.close()
            except Exception as e:
                res[nm]={"error":str(e)[:200]}
        b.close()
    io.open(P.join(ROOT,"audit","v20_dom_%s.json"%tag),"w",encoding="utf-8").write(json.dumps(res,ensure_ascii=False,indent=1))
    return res

pages=sorted(glob.glob(P.join(OUT,"[0-9]*.html")))
r18=run(pages,"v18")
v10_pages=sorted(glob.glob(P.join(V10,"[0-9]*.html")))
r10=run(v10_pages,"v10")

def summarize(res,label):
    out=[]
    out.append("==== %s ====" % label)
    allfs={}; allrad={}
    totGrad=0; totLin=0; totRad=0; totBf=0; totVert=0; totEyebrow=0; totShort=0
    totGrid=0; totGridCards=0; totCard3=0; totCardN=0; totImg=0; noPhoto=0
    out.append("%-12s %6s %6s %6s %6s %6s %6s %6s %5s %5s" % (
      "page","fsN","radN","gradEl","lin/rad","eyebr","shortT","grid","3line","imgs"))
    for nm,d in res.items():
        if "error" in d:
            out.append("%-12s ERROR %s" % (nm,d["error"][:60])); continue
        for k,v in d["fsAll"].items(): allfs[k]=allfs.get(k,0)+v
        for k,v in d["radAll"].items(): allrad[k]=allrad.get(k,0)+v
        totGrad+=d["gradEl"]; totLin+=d["gradLin"]; totRad+=d["gradRad"]
        totBf+=d["backdrop"]; totVert+=d["vertical"]; totEyebrow+=len(d["eyebrows"])
        totShort+=len(d["shortTitles"]); totGrid+=d["gridGroups"]; totGridCards+=d["gridCards"]
        totCard3+=d["card3"]; totCardN+=d["cardN"]; totImg+=d["imgs"]
        if d["noPhoto"]: noPhoto+=1
        out.append("%-12s %6d %6d %6d %6s %6d %6d %6d %5d %5d" % (
          nm,len(d["fsAll"]),len(d["radAll"]),d["gradEl"],"%d/%d"%(d["gradLin"],d["gradRad"]),
          len(d["eyebrows"]),len(d["shortTitles"]),d["gridGroups"],d["card3"],d["imgs"]))
    out.append("  TOTAL gradEl=%d lin=%d rad=%d backdrop=%d vertical=%d eyebrow=%d shortT=%d gridGroups=%d card3/cardN=%d/%d imgs=%d noPhotoPages=%d" % (
      totGrad,totLin,totRad,totBf,totVert,totEyebrow,totShort,totGrid,totCard3,totCardN,totImg,noPhoto))
    out.append("  distinct font-size (all pages, weighted): %s" % (
      " ".join("%s:%d"%(k,v) for k,v in sorted(allfs.items(), key=lambda x:-x[1])[:16])))
    out.append("  distinct radius: %s" % (
      " ".join("%s:%d"%(k,v) for k,v in sorted(allrad.items(), key=lambda x:-x[1])[:14])))
    out.append("  pages with >=1 gradient: %d/%d" % (sum(1 for d in res.values() if d.get("gradEl")),len(res)))
    return "\n".join(out)

txt = summarize(r18,"v18 out/ 13 pages") + "\n\n" + summarize(r10,"v10 html-v10 18 pages")
io.open(P.join(ROOT,"audit","v20_dom.txt"),"w",encoding="utf-8").write(txt)
print(txt.encode("ascii","replace").decode("ascii"))

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Per-screen entry point (largest type + largest photo), plus 5-band tone histogram
and luminance tier area distribution. ASCII output only."""
import io, os, json, glob
import numpy as np
from PIL import Image

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))


def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


BANDS = [(0, 20), (20, 40), (40, 60), (60, 80), (80, 101)]
rows = []
for ver, sub, pat in [("v18", os.path.join(DES, "v18", "shots"), "*.png"),
                      ("v10", os.path.join(WORK, "shots_v10"), "*.png")]:
    for p in sorted(glob.glob(os.path.join(sub, pat))):
        b = os.path.basename(p)
        if b.startswith("_"):
            continue
        L = lab_L(np.asarray(Image.open(p).convert("RGB")))
        n = L.size
        area = [round(float(((L >= lo) & (L < hi)).sum()) / n * 100, 1) for lo, hi in BANDS]
        # tier areas with 2-unit bins, sorted desc
        hist, edges = np.histogram(L, bins=np.arange(0, 102, 2))
        a = np.sort(hist / n * 100)[::-1]
        band = np.percentile(L, [25, 75])
        rows.append({"ver": ver, "file": b,
                     "bands_0_20": area[0], "20_40": area[1], "40_60": area[2],
                     "60_80": area[3], "80_100": area[4],
                     "top_tier": round(float(a[0]), 1),
                     "t3": round(float(a[:3].sum()), 1),
                     "t5": round(float(a[:5].sum()), 1),
                     "n_ge5": int((a >= 5).sum()),
                     "n_ge2": int((a >= 2).sum()),
                     "band25_75": round(float(band[1] - band[0]), 1)})

hdr = ["ver", "file", "bands_0_20", "20_40", "40_60", "60_80", "80_100",
       "top_tier", "t3", "t5", "n_ge5", "n_ge2", "band25_75"]
print(",".join(hdr))
for r in rows:
    print(",".join(str(r[k]) for k in hdr))
io.open(os.path.join(WORK, "tones.json"), "w", encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))

# ---- entry point: largest type + largest photo element per screen ----
JS = r"""
() => {
  const els=[...document.querySelectorAll('*')];
  const txt=[], ph=[];
  for(const e of els){
    const r=e.getBoundingClientRect();
    const fs=parseFloat(getComputedStyle(e).fontSize)||0;
    const own=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join('').trim();
    if(own && r.width>0 && r.height>0) txt.push({t:own.slice(0,26),fs:Math.round(fs),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)});
    const bg=getComputedStyle(e).backgroundImage||'';
    if(/url\(/.test(bg) && r.width*r.height>0) ph.push({area:Math.round(r.width*r.height),x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)});
  }
  txt.sort((a,b)=>b.fs-a.fs);
  ph.sort((a,b)=>b.area-a.area);
  const seen=new Set(), top=[];
  for(const t of txt){ if(seen.has(t.t))continue; seen.add(t.t); top.push(t); if(top.length>=4)break; }
  return {top, ph: ph.slice(0,2)};
}
"""
from playwright.sync_api import sync_playwright
out = []
with sync_playwright() as p:
    br = p.chromium.launch(args=["--force-color-profile=srgb"])
    for ver, files in [("v18", sorted(glob.glob(os.path.join(DES, "v18", "out", "*.html")))),
                       ("v10", sorted(glob.glob(os.path.join(DES, "html-v10", "0[1-6]*.html"))
                                      + glob.glob(os.path.join(DES, "html-v10", "1[0-7]*.html"))))]:
        for f in files:
            pg = br.new_page(viewport={"width": 1440, "height": 900})
            pg.goto("file:///" + f.replace("\\", "/"))
            pg.wait_for_timeout(350)
            d = pg.evaluate(JS)
            d["ver"] = ver
            d["page"] = os.path.basename(f)
            out.append(d)
            pg.close()
    br.close()
io.open(os.path.join(WORK, "entry.json"), "w", encoding="utf-8").write(
    json.dumps(out, ensure_ascii=False, indent=1))
for r in out:
    t = r["top"][0] if r["top"] else {"t": "-", "fs": 0}
    ph = r["ph"][0] if r["ph"] else {"w": 0, "h": 0}
    print(r["ver"], r["page"], "| TOP:", t["fs"], repr(t["t"]),
          "| 2nd:", (r["top"][1]["fs"] if len(r["top"]) > 1 else 0),
          "| photo:", ph["w"], "x", ph["h"])

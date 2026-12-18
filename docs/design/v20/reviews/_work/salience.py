#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Saliency (Itti-Koch-lite: multi-scale DoG on L + chroma) -> first/second fixation,
light-source identifiability (smoothed-field std + argmax), then resolve each fixation
point to the DOM element under it. ASCII output; elements dumped to JSON.

Run: python D:/健脑/docs/design/v20/reviews/_work/salience.py
"""
import io, os, json, glob
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))


def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


def saliency(L, scale=6):
    small = L[::scale, ::scale]
    s = np.zeros_like(small)
    for sigma in (2, 6, 14):
        dog = ndi.gaussian_filter(small, sigma * .35) - ndi.gaussian_filter(small, sigma)
        s += np.abs(dog)
    s = ndi.gaussian_filter(s, 1.6)
    return s, small


def peaks(s, min_dist, k=3):
    f = s.copy()
    out = []
    for _ in range(k):
        i = int(np.argmax(f))
        y, x = divmod(i, f.shape[1])
        out.append((float(f[y, x]), x, y))
        yy, xx = np.ogrid[:f.shape[0], :f.shape[1]]
        f[(yy - y) ** 2 + (xx - x) ** 2 <= min_dist ** 2] = -1e9
    return out


def light_field(L, sigmaf):
    f = ndi.gaussian_filter(L, sigmaf)
    i = int(np.argmax(f))
    y, x = divmod(i, f.shape[1])
    return float(f.std()), float(f.max() - f.min()), x, y


JS_AT = r"""
(pt) => {
  const e = document.elementFromPoint(pt[0], pt[1]);
  if(!e) return null;
  const own=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.textContent.trim()).join('').trim();
  const cs=getComputedStyle(e);
  return {tag:e.tagName, cls:(e.className||'').toString().slice(0,40),
          text:own.slice(0,24), fs:Math.round(parseFloat(cs.fontSize)||0),
          bg:(cs.backgroundColor||''), bgi:(cs.backgroundImage||'').slice(0,60)};
}
"""

rows = []
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    br = p.chromium.launch(args=["--force-color-profile=srgb"])
    for ver, sub, src in [
        ("v18", os.path.join(DES, "v18", "shots"), os.path.join(DES, "v18", "out")),
        ("v10", os.path.join(WORK, "shots_v10"), os.path.join(DES, "html-v10")),
    ]:
        for png in sorted(glob.glob(os.path.join(sub, "*.png"))):
            b = os.path.basename(png)
            if b.startswith("_"):
                continue
            html = os.path.join(src, b.replace(".png", ".html"))
            L = lab_L(np.asarray(Image.open(png).convert("RGB")))
            H, W = L.shape
            s, small = saliency(L)
            sc = W / s.shape[1]
            pk = peaks(s, int(0.16 * W / sc), 3)
            # light source: smoothed field at ~8% of width
            fstd, frng, fx, fy = light_field(L, 0.08 * W)
            r = {"ver": ver, "file": b, "W": W, "H": H,
                 "field_std": round(fstd, 2), "field_range": round(frng, 1),
                 "field_max_x": round(fx / W, 2), "field_max_y": round(fy / H, 2)}
            pts = []
            for k, (v, x, y) in enumerate(pk[:2]):
                px, py = x * sc, y * sc
                r["f%d_x" % (k + 1)] = round(px / W, 2)
                r["f%d_y" % (k + 1)] = round(py / H, 2)
                r["f%d_v" % (k + 1)] = round(v, 1)
                pts.append((px, py))
            r["f_ratio"] = round(pk[0][0] / max(pk[1][0], 1e-6), 2) if len(pk) > 1 else 0
            if os.path.exists(html):
                pg = br.new_page(viewport={"width": W, "height": min(H, 900)})
                pg.goto("file:///" + html.replace("\\", "/"))
                pg.wait_for_timeout(400)
                for k, pt in enumerate(pts):
                    try:
                        d = pg.evaluate(JS_AT, [pt[0], min(pt[1], 899)])
                    except Exception as ex:
                        d = {"err": str(ex)[:40]}
                    r["f%d_el" % (k + 1)] = d
                pg.close()
            rows.append(r)
            e1 = (r.get("f1_el") or {})
            e2 = (r.get("f2_el") or {})
            print(ver, b[:22], "| fieldstd", r["field_std"], "max@",
                  r["field_max_x"], r["field_max_y"],
                  "| F1", r["f1_x"], r["f1_y"], "r=", r["f_ratio"],
                  "|", e1.get("tag"), e1.get("cls", "")[:16], e1.get("fs"),
                  "| F2", e2.get("tag"), e2.get("cls", "")[:16], e2.get("fs"))
    br.close()

io.open(os.path.join(WORK, "salience.json"), "w", encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))

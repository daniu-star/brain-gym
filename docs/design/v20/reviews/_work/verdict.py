#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Per-screen verdict data:
  - F1/F2 fixation on the LOW-FREQUENCY field (pre-blur 12px so 13-16px text is
    suppressed and only 176px type / big blocks survive) + salience ratio
  - light-source identifiability: Pearson r of smoothed field vs distance from
    each corner; report the best corner and |r|
  - material layer count: elements with area >= 25% viewport, and >= 60% viewport
  - soft / sharp / deep area shares
Writes UTF-8 JSON; prints ASCII only.
Run: python D:/健脑/docs/design/v20/reviews/_work/verdict.py
"""
import io, os, json, glob
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from playwright.sync_api import sync_playwright

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))


def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


def box(a, k):
    r = k // 2
    pad = np.pad(a, r, mode="edge")
    ii = pad.cumsum(0).cumsum(1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    H, W = a.shape
    return (ii[k:k + H, k:k + W] - ii[0:H, k:k + W] - ii[k:k + H, 0:W] + ii[0:H, 0:W]) / (k * k)


def peaks(s, min_dist, k=2):
    f = s.copy()
    out = []
    for _ in range(k):
        i = int(np.argmax(f))
        y, x = divmod(i, f.shape[1])
        out.append((float(f[y, x]), x, y))
        yy, xx = np.ogrid[:f.shape[0], :f.shape[1]]
        f[(yy - y) ** 2 + (xx - x) ** 2 <= min_dist ** 2] = -1e9
    return out


JS_AT = r"""
(pt) => {
  let e = document.elementFromPoint(pt[0], pt[1]);
  const chain = [];
  let n = e;
  for (let i = 0; i < 6 && n; i++, n = n.parentElement) {
    const cs = getComputedStyle(n);
    const own = [...n.childNodes].filter(x => x.nodeType === 3).map(x => x.textContent.trim()).join('');
    chain.push({tag: n.tagName, cls: (n.className || '').toString().slice(0, 44),
                text: own.slice(0, 28), fs: Math.round(parseFloat(cs.fontSize) || 0),
                ff: (cs.fontFamily || '').slice(0, 22),
                bgi: (cs.backgroundImage || '').slice(0, 46),
                bgc: cs.backgroundColor});
  }
  return chain;
}
"""

JS_LAYERS = r"""
() => {
  const W = document.documentElement.clientWidth, H = document.documentElement.clientHeight;
  const vp = W * H; let n25 = 0, n60 = 0, big = [];
  for (const e of document.querySelectorAll('body *')) {
    const r = e.getBoundingClientRect();
    const a = Math.max(0, r.width) * Math.max(0, r.height);
    if (a >= .25 * vp) { n25++; if (a >= .60 * vp) { n60++; big.push({cls: (e.className || '').toString().slice(0, 30),
      area: Math.round(a / vp * 100), bgi: (getComputedStyle(e).backgroundImage || '').slice(0, 34)}); } }
  }
  return {n25, n60, big: big.slice(0, 4), W, H};
}
"""

rows = []
with sync_playwright() as pw:
    br = pw.chromium.launch(args=["--force-color-profile=srgb"])
    jobs = [("v18", os.path.join(DES, "v18", "shots"), os.path.join(DES, "v18", "out"))]
    for ver, shot_dir, src_dir in jobs:
        for png in sorted(glob.glob(os.path.join(shot_dir, "*.png"))):
            b = os.path.basename(png)
            if b.startswith("_"):
                continue
            html = os.path.join(src_dir, b.replace(".png", ".html"))
            rgb = np.asarray(Image.open(png).convert("RGB"))
            L = lab_L(rgb)
            H, W = L.shape
            vh = min(H, 900)
            # low-frequency saliency
            Ls = ndi.gaussian_filter(L, 12)
            s = np.zeros_like(Ls[::6, ::6])
            sm = Ls[::6, ::6]
            for sg in (10, 26, 60):
                s = np.add(s, np.abs(ndi.gaussian_filter(sm, sg * .45) - ndi.gaussian_filter(sm, sg)))
            s = ndi.gaussian_filter(s, 2.0)
            sc = W / s.shape[1]
            pk = peaks(s, int(0.18 * W / sc), 2)
            # light source: field vs distance from each corner
            f = ndi.gaussian_filter(L, 0.10 * W)
            ys, xs = np.mgrid[0:H, 0:W]
            best = None
            for name, cx, cy in [("TL", 0, 0), ("TR", W - 1, 0), ("BL", 0, H - 1), ("BR", W - 1, H - 1)]:
                d = np.hypot((xs - cx) / W, (ys - cy) / H)
                fd = f.ravel()[::7]; dd = d.ravel()[::7]
                r = float(np.corrcoef(fd, dd)[0, 1])
                if best is None or r < best[1]:
                    best = (name, r)
            r = {"ver": ver, "file": b, "W": W, "H": H,
                 "light_corner": best[0], "light_r": round(best[1], 2),
                 "field_std": round(float(f.std()), 2)}
            sm_ = ndi.gaussian_filter(L, 15)
            m = sm_; sd = np.sqrt(np.maximum(box(L * L, 15) - box(L, 15) ** 2, 0))
            r["soft_pct"] = round(float((sd < 4).sum()) / L.size * 100, 1)
            r["sharp_pct"] = round(float((sd >= 12).sum()) / L.size * 100, 1)
            r["deep_pct"] = round(float((L < 30).sum()) / L.size * 100, 1)
            r["mid_pct"] = round(float(((L >= 30) & (L < 70)).sum()) / L.size * 100, 1)
            r["lit_pct"] = round(float((L >= 70).sum()) / L.size * 100, 1)
            r["f1_v"] = round(pk[0][0], 1)
            r["f2_v"] = round(pk[1][0], 1) if len(pk) > 1 else 0
            r["f_ratio"] = round(pk[0][0] / max(pk[1][0], 1e-6), 2)
            r["f1_x"] = round(pk[0][1] * sc / W, 2)
            r["f1_y"] = round(pk[0][2] * sc / H, 2)
            if os.path.exists(html):
                pg = br.new_page(viewport={"width": W, "height": vh})
                pg.goto("file:///" + html.replace("\\", "/"))
                pg.wait_for_timeout(420)
                try:
                    r["F1"] = pg.evaluate(JS_AT, [pk[0][1] * sc, min(pk[0][2] * sc, vh - 2)])
                    r["F2"] = pg.evaluate(JS_AT, [pk[1][1] * sc, min(pk[1][2] * sc, vh - 2)])
                    r["layers"] = pg.evaluate(JS_LAYERS)
                except Exception as ex:
                    r["err"] = str(ex)[:60]
                pg.close()
            rows.append(r)
            print(b, "light", r["light_corner"], r["light_r"], "| f_ratio", r["f_ratio"],
                  "| soft", r["soft_pct"], "sharp", r["sharp_pct"], "deep", r["deep_pct"],
                  "| n25", (r.get("layers") or {}).get("n25"),
                  "n60", (r.get("layers") or {}).get("n60"))
    br.close()

io.open(os.path.join(WORK, "verdict.json"), "w", encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))
print("written verdict.json")

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pixel physics: luminance distribution, tiers, corners, blur/edge statistics,
hue span, light centroid, quiet/detail coverage. ASCII output only.

Run: python D:/健脑/docs/design/v20/reviews/_work/pixels.py
"""
import io, os, json, glob
import numpy as np
from PIL import Image

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))  # ...\docs\design

V18 = sorted(glob.glob(os.path.join(DES, "v18", "shots", "*.png")))
V18 = [p for p in V18 if "_sheet" not in p and "_landing-hero" not in p]
V10 = sorted(glob.glob(os.path.join(WORK, "shots_v10", "*.png")))


def lab_L(rgb):
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805],
                  [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = c[..., :3] @ M.T
    xyz /= np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return 116 * f[..., 1] - 16


def box_mean(a, k):
    # integral-image box mean, k odd
    r = k // 2
    pad = np.pad(a, r, mode="edge")
    ii = pad.cumsum(0).cumsum(1)
    ii = np.pad(ii, ((1, 0), (1, 0)))
    H, W = a.shape
    s = (ii[k:k + H, k:k + W] - ii[0:H, k:k + W] - ii[k:k + H, 0:W] + ii[0:H, 0:W])
    return s / (k * k)


def local_std(L, k=15):
    m = box_mean(L, k)
    m2 = box_mean(L * L, k)
    return np.sqrt(np.maximum(m2 - m * m, 0))


def hue_span(rgb):
    c = rgb.astype(np.float32) / 255.0
    mx = c.max(2); mn = c.min(2); d = mx - mn
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    v = mx
    h = np.zeros_like(mx)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    m = (d > 1e-6)
    idx = m & (mx == r); h[idx] = ((g[idx] - b[idx]) / d[idx]) % 6
    idx = m & (mx == g) & (mx != r); h[idx] = (b[idx] - r[idx]) / d[idx] + 2
    idx = m & (mx == b) & (mx != r) & (mx != g); h[idx] = (r[idx] - g[idx]) / d[idx] + 4
    h = h * 60.0
    sel = (s > 0.12) & (v > 0.08) & (v < 0.98)
    if sel.sum() < 500:
        return 0.0, 0.0, 0
    hs = np.sort(h[sel])
    # largest circular gap -> span
    gaps = np.diff(np.concatenate([hs, [hs[0] + 360.0]]))
    span = 360.0 - gaps.max()
    return float(span), float(np.median(s[sel])), int(sel.sum())


def analyse(path):
    im = Image.open(path).convert("RGB")
    rgb = np.asarray(im)
    H, W = rgb.shape[:2]
    # cap very tall pages by taking top viewport-sized band + full-page stats on a subsample
    L = lab_L(rgb)
    out = {"file": os.path.basename(path), "W": W, "H": H}
    q = np.percentile(L, [1, 5, 25, 50, 75, 95, 99])
    out.update(p1=round(q[0], 1), p5=round(q[1], 1), p25=round(q[2], 1),
               p50=round(q[3], 1), p75=round(q[4], 1), p95=round(q[5], 1),
               p99=round(q[6], 1), rng=round(q[5] - q[1], 1))
    # corners: 12% x 12% squares
    cw, ch = max(8, int(W * .12)), max(8, int(H * .12))
    cor = [L[:ch, :cw].mean(), L[:ch, -cw:].mean(), L[-ch:, :cw].mean(), L[-ch:, -cw:].mean()]
    out.update(cTL=round(cor[0], 1), cTR=round(cor[1], 1), cBL=round(cor[2], 1), cBR=round(cor[3], 1),
               cspread=round(max(cor) - min(cor), 1))
    # luminance tiers: 2-unit bins with >=1.5% of pixels
    hist, _ = np.histogram(L, bins=np.arange(0, 102, 2))
    frac = hist / L.size
    out["tiers"] = int((frac >= .015).sum())
    out["tier_dom"] = round(float(frac[frac >= .015].sum()) * 100, 1)
    # coverage via local std
    s = local_std(L, 15)
    out.update(std_med=round(float(np.median(s)), 2), std_p95=round(float(np.percentile(s, 95)), 2))
    tot = s.size
    out["flat_pct"] = round(float((s < 1.2).sum()) / tot * 100, 1)
    out["soft_pct"] = round(float(((s >= 1.2) & (s < 4)).sum()) / tot * 100, 1)
    out["mid_pct"] = round(float(((s >= 4) & (s < 12)).sum()) / tot * 100, 1)
    out["detail_pct"] = round(float((s >= 12).sum()) / tot * 100, 1)
    # edges: Sobel on L
    gx = np.zeros_like(L); gy = np.zeros_like(L)
    gx[:, 1:-1] = L[:, 2:] - L[:, :-2]
    gy[1:-1, :] = L[2:, :] - L[:-2, :]
    g = np.hypot(gx, gy) / 2.0
    out.update(edge_mean=round(float(g.mean()), 2), edge_p99=round(float(np.percentile(g, 99)), 1),
               edge_pct16=round(float((g > 16).sum()) / tot * 100, 2))
    lap = np.abs(4 * L[1:-1, 1:-1] - L[:-2, 1:-1] - L[2:, 1:-1] - L[1:-1, :-2] - L[1:-1, 2:])
    out["hf_ratio"] = round(float(lap.mean() / max(L.std(), 1e-6)), 3)
    # hue
    hs, ch_, nsel = hue_span(rgb)
    out.update(hue_span=round(hs, 1), chroma_med=round(ch_, 3), hue_n=nsel)
    # light geometry: weighted centroid vs center
    wgt = np.clip(L, 0, None) ** 2
    ys, xs = np.mgrid[0:H, 0:W]
    cx = float((wgt * xs).sum() / wgt.sum()) / W - .5
    cy = float((wgt * ys).sum() / wgt.sum()) / H - .5
    out.update(lc_dx=round(cx, 3), lc_dy=round(cy, 3))
    out["dark_pct"] = round(float((L < 22).sum()) / tot * 100, 1)
    out["bright_pct"] = round(float((L > 88).sum()) / tot * 100, 1)
    return out


rows = []
for p in V18:
    r = analyse(p); r["ver"] = "v18"; rows.append(r)
for p in V10:
    r = analyse(p); r["ver"] = "v10"; rows.append(r)

hdr = ["ver", "file", "W", "H", "p5", "p50", "p95", "rng", "tiers", "tier_dom",
       "cTL", "cTR", "cBL", "cBR", "cspread", "std_med", "flat_pct", "soft_pct",
       "mid_pct", "detail_pct", "edge_mean", "edge_p99", "edge_pct16", "hf_ratio",
       "hue_span", "chroma_med", "lc_dx", "lc_dy", "dark_pct", "bright_pct"]
print(",".join(hdr))
for r in rows:
    print(",".join(str(r.get(k, "")) for k in hdr))
io.open(os.path.join(WORK, "pixels.json"), "w", encoding="utf-8").write(
    json.dumps(rows, ensure_ascii=False, indent=1))

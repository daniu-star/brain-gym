#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compare PoC vs v18 shots on the five target metrics, plus glass-edge lift measurement.
ASCII output only.

Run: python D:/健脑/docs/design/v20/reviews/_work/compare_poc.py
"""
import os, numpy as np
from PIL import Image
from scipy import ndimage as ndi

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


def stats(p):
    a = np.asarray(Image.open(p).convert("RGB"))
    L = lab_L(a)
    n = L.size
    q = np.percentile(L, [5, 25, 50, 75, 95, 99])
    m = box(L, 15)
    s = np.sqrt(np.maximum(box(L * L, 15) - m * m, 0))
    f = ndi.gaussian_filter(L, 0.08 * L.shape[1])
    hist, _ = np.histogram(L, bins=np.arange(0, 102, 2))
    a2 = np.sort(hist / n)[::-1]
    lap = np.abs(4 * L[1:-1, 1:-1] - L[:-2, 1:-1] - L[2:, 1:-1] - L[1:-1, :-2] - L[1:-1, 2:])
    return {
        "f": os.path.basename(p),
        "p5": round(q[0], 1), "p50": round(q[2], 1), "p95": round(q[4], 1), "p99": round(q[5], 1),
        "band": round(q[3] - q[1], 1),
        "field_std": round(float(f.std()), 2),
        "field_rng": round(float(f.max() - f.min()), 1),
        "hf": round(float(lap.mean() / max(L.std(), 1e-6)), 3),
        "quiet_dark": round(float(((L < 30) & (s < 4)).sum()) / n * 100, 1),
        "quiet_lit": round(float(((L > 78) & (s < 3)).sum()) / n * 100, 1),
        "top3": round(float(a2[:3].sum()), 1),
        "spec_pct": round(float((L > 72).sum()) / n * 100, 1),
        "edge_pct16": round(float((np.hypot(*np.gradient(L)) > 16).sum()) / n * 100, 2),
    }


targets = [os.path.join(WORK, "poc", "poc-18deg.png"),
           os.path.join(DES, "v18", "shots", "00-cover.png"),
           os.path.join(DES, "v18", "shots", "02-today.png"),
           os.path.join(DES, "v18", "shots", "15-effects.png"),
           os.path.join(DES, "v18", "shots", "05-ai.png"),
           os.path.join(WORK, "shots_v10", "15-explain.png"),
           os.path.join(WORK, "shots_v10", "01-landing.png")]
keys = ["f", "p5", "p50", "p95", "p99", "band", "field_std", "field_rng", "hf",
        "quiet_dark", "quiet_lit", "top3", "spec_pct", "edge_pct16"]
print(",".join(keys))
for p in targets:
    if os.path.exists(p):
        r = stats(p)
        print(",".join(str(r[k]) for k in keys))

# --- glass edge lift probe: PoC glass top edge at y=392, x 96..656 ---
p = os.path.join(WORK, "poc", "poc-18deg.png")
L = lab_L(np.asarray(Image.open(p).convert("RGB")))
col = L[380:404, 300:520].mean(axis=1)
print("\nPOC glass-edge vertical L* profile y=380..403 (mean over x=300..520):")
print(" ".join("%d:%.1f" % (380 + i, v) for i, v in enumerate(col)))
# v18 11-train card edge comparable: find strongest horizontal 3px jump in card region
for name in ["11-train.png", "02-today.png"]:
    pp = os.path.join(DES, "v18", "shots", name)
    L2 = lab_L(np.asarray(Image.open(pp).convert("RGB")))
    d = np.abs(np.diff(L2, axis=0))
    print(name, "max vertical 1px L* jump:", round(float(d.max()), 1),
          "p99.9:", round(float(np.percentile(d, 99.9)), 1))

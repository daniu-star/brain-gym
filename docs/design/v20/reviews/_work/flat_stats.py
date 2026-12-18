#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One flat table of the numbers quoted in 01-art.md, so every figure is re-runnable.
Run: python D:/健脑/docs/design/v20/reviews/_work/flat_stats.py
"""
import os, glob, numpy as np
from PIL import Image
from scipy import ndimage as ndi

WORK = os.path.dirname(os.path.abspath(__file__))
DES = os.path.dirname(os.path.dirname(os.path.dirname(WORK)))
KEYS = ["file", "p5", "p50", "p95", "band2575", "mid4080", "lit70", "deep30",
        "top_bin", "top3bin", "nBins2", "soft4", "sharp12", "fldstd", "hp"]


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


def m(p):
    L = lab_L(np.asarray(Image.open(p).convert("RGB")))
    n = L.size
    q = np.percentile(L, [5, 25, 75, 95])
    hist, _ = np.histogram(L, bins=np.arange(0, 102, 2))
    a = np.sort(hist / n)[::-1]
    sd = np.sqrt(np.maximum(box(L * L, 15) - box(L, 15) ** 2, 0))
    f = ndi.gaussian_filter(L, 0.10 * L.shape[1])
    lap = np.abs(4 * L[1:-1, 1:-1] - L[:-2, 1:-1] - L[2:, 1:-1] - L[1:-1, :-2] - L[1:-1, 2:])
    return [os.path.basename(p)[:20],
            round(q[0], 1), round(np.percentile(L, 50), 1), round(q[3], 1),
            round(q[2] - q[1], 1),
            round(float(((L >= 40) & (L < 80)).sum()) / n * 100, 1),
            round(float((L >= 70).sum()) / n * 100, 1),
            round(float((L < 30).sum()) / n * 100, 1),
            round(float(a[0]), 1), round(float(a[:3].sum()), 1), int((a >= .02).sum()),
            round(float((sd < 4).sum()) / n * 100, 1),
            round(float((sd >= 12).sum()) / n * 100, 1),
            round(float(f.std()), 2),
            round(float(lap.mean() / max(L.std(), 1e-6)), 3)]


print(",".join(KEYS))
groups = [("POC", [os.path.join(WORK, "poc", "poc-18deg.png")]),
          ("v18", sorted(p for p in glob.glob(os.path.join(DES, "v18", "shots", "*.png"))
                         if not os.path.basename(p).startswith("_"))),
          ("v10", sorted(glob.glob(os.path.join(WORK, "shots_v10", "*.png"))))]
allrows = {}
for tag, files in groups:
    print("#", tag)
    for p in files:
        r = m(p)
        print(",".join(str(x) for x in r))
    allrows[tag] = [m(p) for p in files]

print("\n#median  tag," + ",".join(KEYS[1:]))
for tag, rs in allrows.items():
    arr = np.array([r[1:] for r in rs], dtype=float)
    print(tag + "," + ",".join("%.1f" % v for v in np.median(arr, axis=0)))

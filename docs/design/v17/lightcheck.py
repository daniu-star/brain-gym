#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""光照与材料自检：四角亮度、暖区面积、灰阶层级、颗粒。
按 art-director 的三条指标：亮区 >=26%、四角极差 >=18、左上比右下亮 >=14。
用法：python lightcheck.py [shot.png ...]
"""
import sys, os, glob, json
import numpy as np
from PIL import Image

SHOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")


def lum(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def warm(a):
    # R-B >= 17 记为「被暖光照到」
    return (a[..., 0].astype(np.int16) - a[..., 2].astype(np.int16)) >= 17


def grain_slope(g):
    """高频谱斜率：白噪≈0，真实颗粒/照片≈-1。"""
    f = np.fft.fftshift(np.abs(np.fft.fft2(g - g.mean())))
    h, w = f.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2).astype(int)
    prof = np.bincount(r.ravel(), f.ravel()) / np.maximum(np.bincount(r.ravel()), 1)
    n = min(h, w) // 2
    xs = np.log(np.arange(6, n) + 1e-6)
    ys = np.log(prof[6:n] + 1e-9)
    k = np.polyfit(xs, ys, 1)[0]
    return float(k)


def report(path):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im, dtype=np.float64)
    L = lum(a)
    h, w = L.shape
    c = 90
    corners = {
        "TL": float(L[:c, :c].mean()), "TR": float(L[:c, -c:].mean()),
        "BL": float(L[-c:, :c].mean()), "BR": float(L[-c:, -c:].mean()),
    }
    warmpct = float(warm(a).mean() * 100)
    # 灰阶层级：把 L 分 8 档，看有几档占比 >3%
    hist = np.histogram(L, bins=8, range=(0, 255))[0] / L.size
    levels = int((hist > 0.03).sum())
    # 颗粒
    g = L[::2, ::2]
    hp = g - np.asarray(Image.fromarray(g.astype(np.uint8)).filter(
        __import__("PIL.ImageFilter", fromlist=["x"]).GaussianBlur(2)), dtype=np.float64)
    return {
        "file": os.path.basename(path),
        "corners": {k: round(v, 1) for k, v in corners.items()},
        "TL_minus_BR": round(corners["TL"] - corners["BR"], 1),
        "corner_range": round(max(corners.values()) - min(corners.values()), 1),
        "warm_pct": round(warmpct, 1),
        "p5_p50_p95": [round(float(np.percentile(L, 5)), 1),
                       round(float(np.percentile(L, 50)), 1),
                       round(float(np.percentile(L, 95)), 1)],
        "p95_minus_p5": round(float(np.percentile(L, 95) - np.percentile(L, 5)), 1),
        "grey_levels": levels,
        "grain_hp_std": round(float(hp.std()), 2),
        "grain_slope": round(grain_slope(g), 2),
    }


if __name__ == "__main__":
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(SHOT, "*.png")))
    rows = [report(f) for f in files if not f.endswith("_sheet.png")]
    for r in rows:
        ok1 = "OK " if r["warm_pct"] >= 26 else "LOW"
        ok2 = "OK " if r["corner_range"] >= 18 else "LOW"
        ok3 = "OK " if r["TL_minus_BR"] >= 14 else "LOW"
        ok4 = "OK " if r["p95_minus_p5"] >= 18 else "LOW"
        print("%-16s warm %5.1f%%[%s] range %5.1f[%s] TL-BR %6.1f[%s] span %5.1f[%s] "
              "levels %d grain %.2f slope %+.2f" % (
                  r["file"], r["warm_pct"], ok1, r["corner_range"], ok2,
                  r["TL_minus_BR"], ok3, r["p95_minus_p5"], ok4,
                  r["grey_levels"], r["grain_hp_std"], r["grain_slope"]))
    with open(os.path.join(os.path.dirname(SHOT), "audit", "light.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)

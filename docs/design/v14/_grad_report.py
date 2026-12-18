# -*- coding: utf-8 -*-
"""背景渐变实际幅度 + 饱和度分布：证明「渐变写了但看不见」。"""
import os, json
import numpy as np
from PIL import Image

SHOTS = r"D:\健脑\docs\design\_shots10"
FILES = ["11-games", "12-flanker", "13-nback", "14-switch-result",
         "15-explain", "16-coach", "17-refuse"]


def load(f):
    p = os.path.join(SHOTS, f + ".png")
    if not os.path.exists(p):
        p = os.path.join(SHOTS, f.replace("-", "_") + ".png")
    return np.asarray(Image.open(p).convert("RGB")).astype(np.float64)


def bg_profile(a):
    """取每行/每列的「浅色背景」中位色，衡量背景渐变的总幅度。"""
    h, w, _ = a.shape
    L = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    ring = (L > 190) & (L < 252)          # 纸底/浅底，排除纯白卡片与深色文字
    rows, cols = [], []
    for y in range(h):
        m = ring[y]
        if m.sum() > w * 0.25:
            rows.append(np.median(a[y][m], axis=0))
    for x in range(w):
        m = ring[:, x]
        if m.sum() > h * 0.25:
            cols.append(np.median(a[:, x][m], axis=0))
    out = {}
    for name, arr in (("row", rows), ("col", cols)):
        if not arr:
            out[name] = None
            continue
        arr = np.array(arr)
        span = arr.max(0) - arr.min(0)          # 沿该轴的总色差
        steps = np.abs(np.diff(arr, axis=0)).max(1)
        out[name] = {
            "n": len(arr),
            "rgb_first": [int(v) for v in arr[0]],
            "rgb_last": [int(v) for v in arr[-1]],
            "span_rgb": [int(v) for v in span],
            "span_max": int(span.max()),
            "step_mean": round(float(steps.mean()), 3),
            "px_per_level": round(1.0 / max(steps.mean(), 1e-6), 1),
        }
    return out


def sat_hist(a):
    mx = a.max(2); mn = a.min(2)
    chroma = mx - mn
    sat = np.where(mx > 0, chroma / np.maximum(mx, 1) * 255, 0)
    tot = chroma.size
    bands = {
        "灰(chroma<=8)": float((chroma <= 8).mean() * 100),
        "低(9-40)": float(((chroma > 8) & (chroma <= 40)).mean() * 100),
        "中(41-100)": float(((chroma > 40) & (chroma <= 100)).mean() * 100),
        "高(101-180)": float(((chroma > 100) & (chroma <= 180)).mean() * 100),
        "极高(>180)": float((chroma > 180).mean() * 100),
    }
    return {
        "chroma_mean": round(float(chroma.mean()), 1),
        "chroma_p99": int(np.percentile(chroma, 99)),
        "chroma_max": int(chroma.max()),
        "sat_mean": round(float(sat.mean()), 1),
        "bands_pct": {k: round(v, 2) for k, v in bands.items()},
    }


def hue_count(a, min_pct=5.0):
    mx = a.max(2); mn = a.min(2)
    chroma = mx - mn
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    # 简化色相：只对 chroma>12 的像素分 12 个 30° 桶
    import colorsys
    m = chroma > 12
    if m.sum() == 0:
        return {}
    px = a[m].astype(np.uint8)
    hs = []
    for i in range(0, len(px) if len(px) < 400000 else 400000, 7):
        c = px[i]
        h, s, v = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
        hs.append(int(h * 360) // 30 * 30)
    hs = np.array(hs)
    tot = len(hs)
    out = {f"{k}-{k+30}": round(float((hs == k).mean() * 100), 2)
           for k in range(0, 360, 30)}
    out = {k: v for k, v in out.items() if v >= min_pct}
    return out


res = {}
for f in FILES:
    a = load(f)
    h, w, _ = a.shape
    res[f] = {"size": [w, h], "bg": bg_profile(a), "sat": sat_hist(a), "hue": hue_count(a)}
    b = res[f]["bg"]; s = res[f]["sat"]
    print(f"\n===== {f}  {w}x{h}")
    for ax in ("col", "row"):
        v = b[ax]
        if not v:
            print(f"  {ax}: n/a"); continue
        print(f"  {ax}: n={v['n']:3d} {v['rgb_first']} → {v['rgb_last']} | "
              f"总跨度 {v['span_max']:2d}/255 | {v['px_per_level']:.1f}px 换 1 阶")
    print(f"  chroma 均值 {s['chroma_mean']} p99 {s['chroma_p99']} max {s['chroma_max']}")
    print(f"  饱和度分布 {s['bands_pct']}")
    print(f"  色相族(>=5%) {res[f]['hue']}")

json.dump(res, open(r"D:\健脑\docs\design\v14\_grad_stats.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("\nsaved -> docs/design/v14/_grad_stats.json")

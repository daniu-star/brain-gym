# -*- coding: utf-8 -*-
"""Pixel audit of _shots10 screenshots. Read-only."""
import numpy as np, os, json, colorsys
from PIL import Image

D = r"D:\健脏"  # placeholder replaced below
D = r"D:\健脑\docs\design\_shots10"
OUT = r"D:\健脑\docs\design\v14\_pixel_stats.json"
FILES = ["11-games", "12-flanker", "13-nback", "14-switch-result",
         "15-explain", "16-coach", "17-refuse"]

def hsv_arr(a):
    x = a.astype(np.float32) / 255.0
    mx = x.max(2); mn = x.min(2); d = mx - mn
    h = np.zeros_like(mx)
    r, g, b = x[..., 0], x[..., 1], x[..., 2]
    m = d > 1e-6
    idx = (mx == r) & m
    h[idx] = (60 * ((g[idx] - b[idx]) / d[idx]) % 360)
    idx = (mx == g) & m
    h[idx] = 60 * ((b[idx] - r[idx]) / d[idx] + 2)
    idx = (mx == b) & m
    h[idx] = 60 * ((r[idx] - g[idx]) / d[idx] + 4)
    s = np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0)
    return h, s, mx

HUE_NAMES = [(0, 12, "红"), (12, 42, "橙"), (42, 68, "黄"), (68, 100, "黄绿"),
             (100, 155, "绿"), (155, 200, "青"), (200, 255, "蓝"),
             (255, 300, "紫"), (300, 345, "品红"), (345, 360, "红")]

def hue_name(h):
    for a, b, n in HUE_NAMES:
        if a <= h < b: return n
    return "红"

def audit(path):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im)
    H, W = a.shape[:2]
    lum = (0.2126*a[...,0] + 0.7152*a[...,1] + 0.0722*a[...,2])

    # ---------- 1. 色相族 / 饱和度 ----------
    h, s, v = hsv_arr(a)
    chromatic = (s > 0.12) & (v > 0.10)
    fam = {}
    if chromatic.sum() > 0:
        hh = h[chromatic]
        for a0, b0, n in HUE_NAMES:
            c = ((hh >= a0) & (hh < b0)).sum()
            if c: fam[n] = fam.get(n, 0) + int(c)
        tot = sum(fam.values())
        fam = {k: round(x/tot*100, 2) for k, x in sorted(fam.items(), key=lambda t: -t[1])}
    sat_pct = round(float(chromatic.mean()*100), 2)
    sat_vals = s[chromatic] if chromatic.sum() else np.array([0.0])

    # ---------- 2. 区块中值扫描：渐变可见性 ----------
    # 以 8px 为一个台阶，取 24x24 块的中值色，测相邻台阶 RGB 距离
    BS = 24
    blocks = a[:H//BS*BS, :W//BS*BS].reshape(H//BS, BS, W//BS, BS, 3).astype(np.float32)
    med = np.median(blocks, axis=(1, 3))  # (ny, nx, 3)
    dx = np.abs(np.diff(med, axis=1)).mean(axis=2)  # 水平方向相邻台阶
    dy = np.abs(np.diff(med, axis=0)).mean(axis=2)

    # 平台长度：一行里连续几乎不变（<0.5）的块数
    flat_x = (dx < 0.5)
    runs = []
    for row in flat_x:
        c = 0
        for f in row:
            if f: c += 1
            else:
                if c: runs.append(c+1)
                c = 0
        if c: runs.append(c+1)
    plateau_mean = round(float(np.mean(runs)), 1) if runs else 0
    plateau_max = int(max(runs)) if runs else 0

    # ---------- 3. 局部纹理：平坦区比例 ----------
    K = 16
    l2 = lum[:H//K*K, :W//K*K].reshape(H//K, K, W//K, K)
    lstd = l2.std(axis=(1, 3))
    flat_ratio = round(float((lstd < 3).mean()*100), 1)

    # ---------- 4. 墨量剖面 / 纵向节奏 ----------
    bg = np.median(a.reshape(-1, 3), axis=0)
    dist = np.abs(a.astype(np.int16) - bg.astype(np.int16)).sum(2)
    ink = (dist > 60).astype(np.float32)
    rowink = ink.mean(axis=1)
    colink = ink.mean(axis=0)
    total = ink.sum()
    if total > 0:
        ys = np.arange(H)[:, None] * np.ones((1, W))
        xs = np.ones((H, 1)) * np.arange(W)[None, :]
        cy = float((ink*ys).sum()/total)/H*100
        cx = float((ink*xs).sum()/total)/W*100
    else:
        cy = cx = 0
    # 上/中/下三段质量
    thirds = [round(float(ink[:H//3].mean()*100), 2),
              round(float(ink[H//3:2*H//3].mean()*100), 2),
              round(float(ink[2*H//3:].mean()*100), 2)]
    # 最大空白带
    blank_rows = np.where(rowink < 0.002)[0]
    bands, cur = [], None
    for y in blank_rows:
        if cur and y == cur[1]+1: cur = (cur[0], y)
        else:
            if cur: bands.append(cur[1]-cur[0]+1)
            cur = (y, y)
    if cur: bands.append(cur[1]-cur[0]+1)
    bands = sorted((int(x) for x in bands), reverse=True)

    # ---------- 5. 边缘 → 网格对齐率 ----------
    g = lum
    gx = np.abs(np.diff(g, axis=1))
    gy = np.abs(np.diff(g, axis=0))
    ex = (gx > 12).mean(axis=0)
    ey = (gy > 12).mean(axis=1)
    def peaks(prof, th=0.035):
        out = []
        for i in range(1, len(prof)-1):
            if prof[i] > th and prof[i] >= prof[i-1] and prof[i] >= prof[i+1]:
                out.append(i)
        return out
    px = peaks(ex); py = peaks(ey)
    def align(vals, m):
        if not vals: return 0.0, 0, 0
        ok = sum(1 for v in vals if (v % m) == 0 or (v % m) == m-1 or (v % m) == 1)
        return round(ok/len(vals)*100, 1), ok, len(vals)
    ax8 = align(px, 8); ay8 = align(py, 8)
    ax4 = align(px, 4); ay4 = align(py, 4)
    # 间距分布（相邻竖边距离）
    def gaps(vals):
        d = [vals[i+1]-vals[i] for i in range(len(vals)-1)]
        d = [x for x in d if x >= 4]
        if not d: return {}, 0
        from collections import Counter
        c = Counter(d)
        return dict(c.most_common(8)), len(set(d))
    gx8, ux = gaps(px); gy8, uy = gaps(py)

    # ---------- 6. 颜色数（量化 5bit） ----------
    q = (a >> 3).astype(np.int32)
    qc = (q[...,0] << 10) | (q[...,1] << 5) | q[...,2]
    uniq5 = int(np.unique(qc).size)

    # ---------- 7. 采样点 ----------
    pts = {
        "左上(20,20)": a[20, 20].tolist(),
        "右上(20,1420)": a[20, 1420].tolist(),
        "中心(450,720)": a[450, 720].tolist(),
        "左下(880,20)": a[880, 20].tolist(),
        "右下(880,1420)": a[880, 1420].tolist(),
        "上中(10,720)": a[10, 720].tolist(),
        "下中(890,720)": a[890, 720].tolist(),
    }

    # ---------- 8. 对比度：极亮/极暗占比 ----------
    dark = round(float((lum < 40).mean()*100), 1)
    light = round(float((lum > 215).mean()*100), 1)

    # ---------- 9. 玻璃探测：大平坦面 + 微弱内描边 ----------
    # 统计「局部均值与全图背景差 2~25 且 lstd<2」的块 = 可能被当作玻璃的面
    bmed = med.mean(axis=2)
    bstd = med.std(axis=2)
    glass_like = ((np.abs(bmed - bg.mean()) < 26) & (bmed > 25) & (bmed < 235) & (bstd < 2.0))
    glass_ratio = round(float(glass_like.mean()*100), 1)

    return {
        "size": [W, H],
        "bg_median_hex": "#%02X%02X%02X" % tuple(int(x) for x in bg),
        "hue_families": fam, "hue_family_count": len(fam),
        "chromatic_pct": sat_pct,
        "sat_mean": round(float(sat_vals.mean()), 3),
        "sat_p90": round(float(np.percentile(sat_vals, 90)), 3),
        "grad_step_dx_mean": round(float(dx.mean()), 3),
        "grad_step_dy_mean": round(float(dy.mean()), 3),
        "plateau_mean_blocks": plateau_mean, "plateau_max_blocks": plateau_max,
        "flat_area_pct": flat_ratio,
        "ink_centroid": [round(cx, 1), round(cy, 1)],
        "ink_thirds_pct": thirds,
        "max_blank_bands_px": bands[:6],
        "v_edges": len(px), "h_edges": len(py),
        "grid8_x_pct": ax8[0], "grid8_y_pct": ay8[0],
        "grid4_x_pct": ax4[0], "grid4_y_pct": ay4[0],
        "edge_gaps_x": gx8, "edge_gap_unique_x": ux,
        "edge_gaps_y": gy8, "edge_gap_unique_y": uy,
        "unique_colors_5bit": uniq5,
        "samples": {k: "#%02X%02X%02X" % tuple(v) for k, v in pts.items()},
        "lum_dark_pct": dark, "lum_light_pct": light,
        "glass_like_pct": glass_ratio,
    }

res = {}
for f in FILES:
    res[f] = audit(os.path.join(D, f + ".png"))
json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("OK", OUT)
for f in FILES:
    d = res[f]
    print(f, "| hue=", d["hue_family_count"], d["hue_families"],
          "| flat%=", d["flat_area_pct"], "| grad dx=", d["grad_step_dx_mean"],
          "| cy=", d["ink_centroid"][1], "| g8x=", d["grid8_x_pct"], "g8y=", d["grid8_y_pct"])

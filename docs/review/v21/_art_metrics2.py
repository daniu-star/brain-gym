# -*- coding: utf-8 -*-
"""v21 art metrics pass 2: semantic focus, light source direction, empty holes, banding."""
import io
import json
import os

import numpy as np
from PIL import Image

QA = r"C:/tmp/v20/qa/"
BG = os.path.join("apps", "web", "assets", "bg")
SCREENS = ["00-cover", "01-landing", "02-today", "03-trend", "05-ai",
           "08-switch", "11-train", "12-flanker", "13-nback", "14-settle",
           "07-mobile"]

NODES = json.load(io.open("C:/tmp/v20/qa/nodes.json", encoding="utf-8"))
# 额外已知的非文字内容区（CSS px）：趋势图 / 训练刺激 / 手机屏板
EXTRA = {
    "03-trend": [(0, 408, 1440, 804)],
    "07-mobile": [(443, 52, 1006, 1276)],
}


def luma(a):
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def focus_ratio(L):
    b = 32
    h, w = (L.shape[0] // b) * b, (L.shape[1] // b) * b
    G = L[:h, :w].reshape(h // b, b, w // b, b).mean(axis=(1, 3))
    med = float(np.median(G))
    iy, ix = np.unravel_index(np.argmax(G), G.shape)
    y0, y1 = max(0, iy - 1), min(G.shape[0], iy + 2)
    x0, x1 = max(0, ix - 1), min(G.shape[1], ix + 2)
    return med, float(G[y0:y1, x0:x1].mean()), (int(ix) * 16, int(iy) * 16)


def semantic_focus(rgb, L, name):
    ns = NODES[name]["nodes"]
    hero = max(ns, key=lambda n: n["fs"])
    x, y, w, h = hero["x"], hero["y"], hero["w"], hero["h"]
    x0, y0 = int(max(0, x - 8) * 2), int(max(0, y - 8) * 2)
    x1, y1 = int(min(rgb.shape[1] / 2, x + w + 8) * 2), int(min(rgb.shape[0] / 2, y + h + 8) * 2)
    box = L[y0:y1, x0:x1]
    bg = float(np.median(L))
    # 背景：整屏去掉 hero 框后的中位数
    mask = np.ones_like(L, dtype=bool)
    mask[y0:y1, x0:x1] = False
    bg2 = float(np.median(L[mask]))
    return {
        "hero_fs": hero["fs"],
        "hero_css": [round(x, 1), round(y, 1), round(w, 1), round(h, 1)],
        "hero_mean": round(float(box.mean()), 1),
        "bg_median": round(bg2, 1),
        "ratio": round(float(box.mean()) / max(1.0, bg2), 3),
    }


def light(rgb, L):
    H, W = L.shape
    hi = L > np.percentile(L, 99.6)
    ys, xs = np.nonzero(hi)
    cx = float(xs.mean()) / W if len(xs) else 0.5
    cy = float(ys.mean()) / H if len(ys) else 0.5
    dx = cx - 0.5
    dy = cy - 0.5
    ang = float(np.degrees(np.arctan2(-dy, dx)))  # 0=right, 90=up
    lab = ""
    if abs(dx) < 0.07 and abs(dy) < 0.07:
        lab = "center"
    else:
        hz = "L" if dx < 0 else "R"
        vt = "T" if dy < 0 else "B"
        lab = ("top-" if dy < 0 else "bottom-") + ("left" if dx < 0 else "right")
    # 亮部包围盒
    bb = [round(float(xs.min()) / W * 100, 1), round(float(ys.min()) / H * 100, 1),
          round(float(xs.max()) / W * 100, 1), round(float(ys.max()) / H * 100, 1)] if len(xs) else [0, 0, 0, 0]
    return {"centroid_pct": [round(cx * 100, 1), round(cy * 100, 1)],
            "vector": [round(dx, 2), round(dy, 2)], "angle_deg": round(ang, 1),
            "dir": lab, "bright_bbox_pct": bb,
            "bright_share_pct": round(float(hi.mean()) * 100, 2)}


def max_rect(mat):
    """最大全 1 矩形（0/1 uint8 矩阵），返回 (面积, x0,y0,x1,y1) 以 cell 计。"""
    rows, cols = mat.shape
    h = np.zeros(cols, dtype=np.int32)
    best = (0, 0, 0, 0, 0)
    prev_row = mat.astype(np.int8)
    for y in range(rows):
        h = np.where(prev_row[y] == 1, h + 1, 0)
        stack = []
        for x in range(cols + 1):
            cur = h[x] if x < cols else 0
            start = x
            while stack and stack[-1][1] > cur:
                sx, sh = stack.pop()
                area = sh * (x - sx)
                if area > best[0]:
                    best = (area, int(sx), int(y - sh + 1), int(x), int(y + 1))
                start = sx
            stack.append((start, cur))
    return best


def empty_hole(rgb, L, name):
    crop = L[:, :int(min(rgb.shape[1], 2880))]
    cell = 16
    Hc = int(L.shape[0] / 2 // cell)
    Wc = int(min(1440, rgb.shape[1] / 2) // cell)
    content = np.zeros((Hc, Wc), dtype=np.uint8)
    ns = NODES[name]["nodes"] if name in NODES else []
    for n in ns:
        x0 = max(0, int((n["x"] - 10) // cell)); x1 = min(Wc, int((n["x"] + n["w"] + 10) // cell) + 1)
        y0 = max(0, int((n["y"] - 10) // cell)); y1 = min(Hc, int((n["y"] + n["h"] + 10) // cell) + 1)
        content[y0:y1, x0:x1] = 1
    for (ex0, ey0, ex1, ey1) in EXTRA.get(name, []):
        content[max(0, ey0 // cell):min(Hc, ey1 // cell), max(0, ex0 // cell):min(Wc, ex1 // cell)] = 1
    # 图像本身有细节的格子也算内容
    b = cell * 2
    h2 = (L.shape[0] // b) * b; w2 = (L.shape[1] // b) * b
    std = np.zeros((Hc, Wc))
    a = L[:h2, :w2].reshape(h2 // b, b, w2 // b, b).std(axis=(1, 3))
    hh = min(Hc, a.shape[0]); ww = min(Wc, a.shape[1])
    std[:hh, :ww] = a[:hh, :ww]
    content |= (std > 3.0).astype(np.uint8)
    free = (1 - content).astype(np.int8)
    area, x0, y0, x1, y1 = max_rect(free)
    tot = float(Hc * Wc)
    css = [x0 * cell, y0 * cell, x1 * cell, y1 * cell]
    inside = L[y0 * cell * 2:y1 * cell * 2, x0 * cell * 2:x1 * cell * 2]
    return {"hole_area_pct": round(area / tot * 100, 1), "hole_css": css,
            "hole_mean": round(float(inside.mean()), 1) if inside.size else 0,
            "hole_std": round(float(inside.std()), 2) if inside.size else 0,
            "featureless_pct": round(float((std <= 3.0).mean()) * 100, 1)}


def banding(L):
    # 用最平滑的 30 行（std 最小）统计「相邻像素相等」比例与去重级数
    rowstd = L.std(axis=1)
    idx = np.argsort(rowstd)[:30]
    rows = L[idx]
    d = np.abs(np.diff(rows, axis=1))
    flat = float((d == 0).mean())
    uniq = float(np.mean([len(np.unique(np.round(r).astype(np.int32))) for r in rows]))
    return {"flat_run_pct": round(flat * 100, 1), "levels_per_row": round(uniq, 1)}


def bg_check(name):
    p = os.path.join(BG, name + ".webp")
    im = Image.open(p).convert("RGB")
    a = np.asarray(im, dtype=np.float32)
    L = luma(a)
    from PIL import ImageFilter
    sm = np.asarray(Image.fromarray(L.astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32)
    hp = L - sm
    gx = float(np.abs(np.diff(L, axis=1)).mean())
    return {"px": list(im.size), "kb": round(os.path.getsize(p) / 1024, 1),
            "hf_mean": round(float(np.abs(hp).mean()), 3),
            "grad_x": round(gx, 2)}


def main():
    from PIL import ImageFilter  # noqa
    out = {}
    for name in SCREENS:
        im = Image.open(QA + name + ".png").convert("RGB")
        rgb = np.asarray(im, dtype=np.float32)
        L = luma(rgb)
        med, foc, hot = focus_ratio(L)
        out[name] = {
            "css": [im.width // 2, im.height // 2],
            "meanL": round(float(L.mean()), 1),
            "hot": {"bg": round(med, 1), "focus": round(foc, 1),
                    "ratio": round(foc / max(1.0, med), 3), "xy": list(hot)},
            "sem": semantic_focus(rgb, L, name) if name in NODES else None,
            "light": light(rgb, L),
            "hole": empty_hole(rgb, L, name),
            "band": banding(L),
            "bgwebp": bg_check(name),
        }
        s = out[name]
        print("%-11s sem=%s light=%s bright=%s hole=%s%% @%s band=%s webp=%sKB hf=%.3f"
              % (name, s["sem"]["ratio"] if s["sem"] else "na", s["light"]["dir"],
                 s["light"]["bright_share_pct"], s["hole"]["hole_area_pct"],
                 s["hole"]["hole_css"], s["band"], s["bgwebp"]["kb"], s["bgwebp"]["hf_mean"]))
    io.open("docs/review/v21/_art_metrics2.json", "w", encoding="utf-8").write(
        json.dumps(out, ensure_ascii=False, indent=1))
    print("ok")


if __name__ == "__main__":
    main()

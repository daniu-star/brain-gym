# -*- coding: utf-8 -*-
"""v21 art metrics. ASCII output only. Screenshots are 2x device px (CSS = dev/2)."""
import io
import json
import math
import os

import numpy as np
from PIL import Image

QA = r"C:/tmp/v20/qa/"
BG = os.path.join("apps", "web", "assets", "bg")
OUT = os.path.join("docs", "review", "v21", "_art_metrics.json")

SCREENS = ["00-cover", "01-landing", "02-today", "03-trend", "05-ai",
           "08-switch", "11-train", "12-flanker", "13-nback", "14-settle",
           "07-mobile"]

TOKENS = {
    "void_#08070a": (8, 7, 10), "n900_#0d0b0c": (13, 11, 12), "n800_#14100e": (20, 16, 14),
    "n700_#1c1713": (28, 23, 19), "n600_#272019": (39, 32, 25), "n500_#342b22": (52, 43, 34),
    "glow_hi_#fff2dc": (255, 242, 220), "glow1_#ffddae": (255, 221, 174),
    "glow2_#f0a868": (240, 168, 104), "glow3_#c97a3e": (201, 122, 62),
    "cool1_#7c9a94": (124, 154, 148), "cool2_#46605c": (70, 96, 92),
    "paper_#f3ecdd": (243, 236, 221), "paper2_#e4dac6": (228, 218, 198),
    "t1_#f6eee0": (246, 238, 224), "t2_#c4b9a8": (196, 185, 168), "t3_#b5a78f": (181, 167, 143),
    "cinnabar_#d9603a": (217, 96, 58), "cinnabar_dim_#a6472a": (166, 71, 42),
}


def luma(rgb):
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]


def blocks(arr, b):
    h, w = (arr.shape[0] // b) * b, (arr.shape[1] // b) * b
    a = arr[:h, :w]
    return a.reshape(h // b, b, w // b, b).mean(axis=(1, 3))


def load(name):
    im = Image.open(QA + name + ".png").convert("RGB")
    return np.asarray(im, dtype=np.float32)


def focus_ratio(L):
    # 16-px CSS blocks (32 device); focus = 5x5 neighbourhood of the hottest block
    G = blocks(L, 32)
    med = float(np.median(G))
    iy, ix = np.unravel_index(np.argmax(G), G.shape)
    y0, y1 = max(0, iy - 2), min(G.shape[0], iy + 3)
    x0, x1 = max(0, ix - 2), min(G.shape[1], ix + 3)
    foc = float(G[y0:y1, x0:x1].mean())
    return med, foc, foc / med, (int(ix) * 16, int(iy) * 16)


def empty_hole(L, W, H):
    b = 32
    G = blocks(L, b)
    S = blocks(L, b * 1)  # placeholder
    # block std via reshape
    h, w = (L.shape[0] // b) * b, (L.shape[1] // b) * b
    a = L[:h, :w].reshape(L.shape[0] // b, b, L.shape[1] // b, b)
    std = a.std(axis=(1, 3))
    mean = a.mean(axis=(1, 3))
    cand = (std < 4.0) & (mean < 110.0)
    # only keep blocks inside the board, ignore 1-block border
    cand[0, :] = False; cand[-1, :] = False; cand[:, 0] = False; cand[:, -1] = False
    # largest 4-connected component
    best = 0; bbox = None
    lab = np.zeros(cand.shape, dtype=np.int32)
    cid = 0
    for y in range(cand.shape[0]):
        for x in range(cand.shape[1]):
            if cand[y, x] and lab[y, x] == 0:
                cid += 1
                stack = [(y, x)]; lab[y, x] = cid; n = 0
                ymin = ymax = y; xmin = xmax = x
                while stack:
                    cy, cx = stack.pop(); n += 1
                    ymin = min(ymin, cy); ymax = max(ymax, cy)
                    xmin = min(xmin, cx); xmax = max(xmax, cx)
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = cy + dy, cx + dx
                        if 0 <= ny < cand.shape[0] and 0 <= nx < cand.shape[1] \
                                and cand[ny, nx] and lab[ny, nx] == 0:
                            lab[ny, nx] = cid; stack.append((ny, nx))
                if n > best:
                    best = n
                    bbox = (int(xmin) * 16, int(ymin) * 16, (int(xmax) + 1) * 16, (int(ymax) + 1) * 16)
    area = cand.mean()
    return best, bbox, area


HUES = ["red", "orange", "yellow", "yellow-green", "green", "spring",
        "cyan", "azure", "blue", "violet", "magenta", "rose"]


def hues(rgb):
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(axis=2); mn = rgb.min(axis=2)
    v = mx / 255.0
    s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0.0)
    h = np.zeros_like(mx)
    with np.errstate(invalid="ignore", divide="ignore"):
        h = np.where(mx == r, (g - b) / np.maximum(mx - mn, 1e-6), h)
        h = np.where((mx == g) & (mx != r), 2 + (b - r) / np.maximum(mx - mn, 1e-6), h)
        h = np.where((mx == b) & (mx != g) & (mx != r), 4 + (r - g) / np.maximum(mx - mn, 1e-6), h)
    h = (h * 60.0) % 360.0
    keep = (s >= 0.12) & (v >= 0.10)
    idx = (h / 30.0).astype(np.int32) % 12
    counts = np.bincount(idx[keep].ravel(), minlength=12).astype(np.float64)
    tot = max(1.0, keep.sum())
    return counts / tot, int(keep.sum())


def palette_share(rgb, step=4):
    a = rgb[::step, ::step].reshape(-1, 3).astype(np.int32)
    names = list(TOKENS)
    pal = np.array([TOKENS[n] for n in names], dtype=np.int32)
    d = ((a[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    near = d.min(axis=1) < 70 * 70
    lab = d.argmin(axis=1)
    keep = lab[near]
    cnt = np.bincount(keep, minlength=len(names)).astype(np.float64)
    share = cnt / max(1.0, near.sum())
    return {names[i]: round(float(share[i]) * 100, 2) for i in range(len(names)) if share[i] > 0.004}


def texture_stats(L):
    # row-mean periodicity: scanline detection on a text-free strip
    rows = L.mean(axis=1)
    best = (0.0, 0)
    for p in (2, 3, 4, 5, 6, 8):
        if len(rows) < 4 * p:
            continue
        a = rows[:-p]; b = rows[p:]
        sd = a.std()
        if sd <= 0:
            continue
        cor = float(np.corrcoef(a, b)[0, 1])
        best = max(best, (cor, p))
    # high frequency energy
    dx = np.abs(np.diff(L, axis=1)).mean()
    dy = np.abs(np.diff(L, axis=0)).mean()
    return best, float(dx), float(dy)


def blockiness(L):
    # 8x8 grid boundary vs interior step ratio (works on the 2x device raster)
    a = L
    colmean = a.mean(axis=0)
    rowmean = a.mean(axis=1)
    def ratio(v, period=8):
        if len(v) < 4 * period:
            return 0.0
        bnd = np.abs(np.diff(v))[period - 1::period].mean()
        inn = np.abs(np.diff(v))
        return float(bnd / max(1e-6, inn.mean()))
    return ratio(colmean), ratio(rowmean)


def level_steps(L, patch):
    x0, y0, x1, y1 = patch
    p = L[y0:y1, x0:x1]
    row = p[p.shape[0] // 2]
    u = np.unique(np.round(row).astype(np.int32))
    return int(len(u)), float(np.max(np.diff(u))) if len(u) > 1 else 0.0


def main():
    res = {}
    for name in SCREENS:
        rgb = load(name)
        H, W = rgb.shape[:2]
        L = luma(rgb)
        med, foc, ratio, hot = focus_ratio(L)
        nblk, bbox, earea = empty_hole(L, W, H)
        hshare, hkeep = hues(rgb)
        pal = palette_share(rgb)
        tex, dx, dy = texture_stats(L)
        blk = blockiness(L)
        # a bright patch 200x200 near the hot block for banding check
        hx, hy = hot
        px0 = max(0, min(W - 200, hx * 2)); py0 = max(0, min(H - 200, hy * 2))
        lv, lstep = level_steps(L, (px0, py0, px0 + 200, py0 + 200))
        css = (W // 2, H // 2)
        res[name] = {
            "empty_blocks": int(nblk),
            "css": css,
            "dev": [W, H],
            "meanL": round(float(L.mean()), 1),
            "bg_median": round(med, 1),
            "focus": round(foc, 1),
            "ratio": round(ratio, 3),
            "focus_css_xy": [hot[0], hot[1]],
            "dark_share": round(float((L < 40).mean()) * 100, 1),
            "bright_share": round(float((L > 180).mean()) * 100, 1),
            "empty_area_pct": round(float(earea) * 100, 1),
            "empty_hole_pct": round(float(nblk) / 1000.0, 3),
            "empty_bbox_css": bbox,
            "hue_share": {HUES[i]: round(float(hshare[i]) * 100, 2) for i in range(12) if hshare[i] > 0.02},
            "hue_bins_over2pct": int((hshare > 0.02).sum()),
            "palette": pal,
            "period": [int(tex[1]), round(float(tex[0]), 3)],
            "grad_x": round(dx, 2), "grad_y": round(dy, 2),
            "block8_x": round(blk[0], 3), "block8_y": round(blk[1], 3),
            "band_levels": lv, "band_maxstep": round(lstep, 1),
        }
        print("%-11s css=%s meanL=%5.1f bg=%5.1f foc=%5.1f ratio=%.2f empty=%4.1f%% hues=%d blk=%.2f/%.2f bandL=%d step=%.1f per=%d cor=%.2f"
              % (name, css, L.mean(), med, foc, ratio, earea * 100, res[name]["hue_bins_over2pct"],
                 blk[0], blk[1], lv, lstep, tex[1], tex[0]))
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(res, ensure_ascii=False, indent=1))
    print("wrote", OUT)


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Composite the CSS radial-gradient 'light net' over the base colour and report
the luminance envelope + how much of the canvas is effectively one flat colour."""

import math, io, os

def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def L(rgb):
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)

def over(base, color, a):
    return tuple(base[i] * (1 - a) + color[i] * a for i in range(3))

def alpha_at(px, py, cx, cy, rx, ry, A, stop=0.66):
    dx = (px - cx) / rx
    dy = (py - cy) / ry
    t = math.sqrt(dx * dx + dy * dy)
    if t >= stop:
        return 0.0
    return A * (1.0 - t / stop)

def composite(W, H, base, layers, nx=16, ny=16):
    pts = []
    for j in range(ny):
        for i in range(nx):
            x = (i + 0.5) / nx * W
            y = (j + 0.5) / ny * H
            c = base
            for (cx, cy, rx, ry, A, col) in layers:
                a = alpha_at(x, y, cx, cy, rx, ry, A)
                if a > 0:
                    c = over(c, col, a)
            pts.append(((x, y), tuple(int(round(v)) for v in c)))
    return pts

def hexs(rgb):
    return "#%02X%02X%02X" % rgb

def report(name, W, H, base, layers, label_layers):
    pts = composite(W, H, base, layers)
    Ls = [(L(c), c, p) for p, c in pts]
    Ls.sort()
    lo, hi = Ls[0], Ls[-1]
    print("=" * 74)
    print(name, " canvas %dx%d  base %s" % (W, H, hexs(base)))
    print("  合成底色最暗:", hexs(lo[1]), "L=%.4f" % lo[0], "at", tuple(int(v) for v in lo[2]))
    print("  合成底色最亮:", hexs(hi[1]), "L=%.4f" % hi[0], "at", tuple(int(v) for v in hi[2]))
    print("  亮度比 (最亮/最暗): %.2fx" % ((hi[0] + 0.05) / (lo[0] + 0.05)))
    # flatness: how many sample points sit within +-2% of the median luminance
    med = sorted(x[0] for x in Ls)[len(Ls) // 2]
    flat = [x for x in Ls if abs(x[0] - med) / (med + 1e-6) < 0.02]
    print("  落在中位亮度 ±2%% 内的采样点: %d/%d = %.0f%%" %
          (len(flat), len(Ls), 100.0 * len(flat) / len(Ls)))
    # banding estimate: max alpha range per screen and implied sRGB steps
    for (cx, cy, rx, ry, A, col), lab in zip(layers, label_layers):
        span = 2 * rx * 0.66  # visible fade distance in px across the gradient
        steps = A * (col[1])  # crude
        print("  · %s  A=%.2f  fade span≈%dpx  → 8bit 上每 %.1fpx 一个色阶" %
              (lab, A, int(span), span / max(1, A * 85.0)))
    print()


# ---- 01 landing ----
base01 = (18, 17, 20)
layers01 = [
    (259, -163, 550, 390, .34, (255, 143, 90)),
    (1382, 381, 450, 350, .30, (46, 122, 111)),
    (662, 1252, 380, 310, .10, (214, 242, 95)),
    (1181, 2341, 450, 380, .14, (255, 143, 90)),
]
report("01-landing", 1440, 2722, base01, layers01,
       ["主光 橙 .34", "侧光 青 .30", "反射 青柠 .10", "方向 橙 .14"])

# ---- 04 settlement ----
base04 = (18, 17, 20)
layers04 = [
    (173, -102, 450, 320, .26, (255, 143, 90)),
    (1411, 901, 380, 310, .26, (46, 122, 111)),
    (893, 410, 300, 240, .07, (214, 242, 95)),
]
report("04-settlement", 1440, 1024, base04, layers04,
       ["主光 橙 .26", "侧光 青 .26", "反射 青柠 .07"])

# ---- 02 today ----
base02 = (246, 242, 233)
layers02 = [
    (86, -123, 460, 360, .24, (255, 143, 90)),
    (1411, 61, 380, 320, .15, (46, 122, 111)),
    (806, 1147, 320, 260, .12, (214, 242, 95)),
]
report("02-today", 1440, 1024, base02, layers02,
       ["主光 橙 .24", "侧光 青 .15", "反射 青柠 .12"])

# ---- 05 trend ----
base05 = (246, 242, 233)
layers05 = [
    (58, -82, 440, 320, .18, (255, 143, 90)),
    (1440, 102, 360, 300, .14, (46, 122, 111)),
]
report("05-trend", 1440, 1024, base05, layers05,
       ["主光 橙 .18", "侧光 青 .14"])

# ---- how much does a 12px gaussian blur change a 550px-radius gradient? ----
print("=" * 74)
print("blur(12px) 对 backdrop 的实际影响")
for rad in (550, 450, 380, 320, 240):
    # spatial period proxy = radius; gaussian transfer for sigma=12
    sigma = 12.0
    k = 2 * math.pi / (rad * 3.0)   # generous: treat full fade as ~3 radii
    T = math.exp(-(sigma ** 2) * (k ** 2) / 2)
    print("  backdrop 特征半径 %4dpx → blur12 传递函数 = %.6f  (差异 %.4f%%)" %
          (rad, T, (1 - T) * 100))

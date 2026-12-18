# -*- coding: utf-8 -*-
"""v4 背景合成：把实拍照片 + 光网 + 噪点 + 暗角 一次性烧成每屏底图。
产物：docs/design/v4/bg-*.jpg
并输出每个文字区的实测亮度，用于选文字颜色与验证对比度。
"""
import os, json
import numpy as np
from PIL import Image, ImageOps, ImageFilter

RAW = "docs/design/assets/raw"
OUT = "docs/design/v4"
os.makedirs(OUT, exist_ok=True)

PAPER   = (246, 242, 233)
NIGHT   = (11, 13, 15)
BONE    = (233, 217, 196)
TERRA   = (176, 73, 29)
TEAL    = (46, 122, 111)
LIME    = (214, 242, 95)
ORANGE  = (255, 143, 90)


def load(name, w, h):
    im = Image.open(os.path.join(RAW, name)).convert("RGB")
    return ImageOps.fit(im, (w, h), method=Image.LANCZOS, centering=(0.5, 0.5))


def duotone(im, dark, light, gamma=1.0):
    l = np.asarray(im.convert("L"), dtype=np.float32) / 255.0
    l = np.clip(l, 0, 1) ** gamma
    d = np.array(dark, dtype=np.float32)
    li = np.array(light, dtype=np.float32)
    out = d[None, None, :] * (1 - l[..., None]) + li[None, None, :] * l[..., None]
    return out


def radial(canvas, cx, cy, rx, ry, color, alpha, mode="screen"):
    h, w = canvas.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - cx) / max(rx, 1)) ** 2 + ((yy - cy) / max(ry, 1)) ** 2)
    m = np.clip(1 - d, 0, 1) ** 2 * alpha
    c = np.array(color, dtype=np.float32)
    if mode == "screen":
        return canvas + (255 - canvas) * m[..., None] * (c[None, None, :] / 255.0) * 0.9
    else:  # multiply
        return canvas * (1 - m[..., None] * (1 - c[None, None, :] / 255.0))


def vertical_scrim(canvas, stops):
    """stops: [(y_ratio, color, alpha)] 自上而下插值叠加"""
    h, w = canvas.shape[:2]
    ys = np.arange(h, dtype=np.float32) / h
    acc = np.zeros((h, w, 3), dtype=np.float32)
    pos = np.array([s[0] for s in stops], dtype=np.float32)
    cols = np.array([s[1] for s in stops], dtype=np.float32)
    alph = np.array([s[2] for s in stops], dtype=np.float32)
    for ci in range(3):
        acc[:, :, ci] = np.interp(ys, pos, cols[:, ci])[:, None]
    al = np.interp(ys, pos, alph)[:, None, None]
    return canvas * (1 - al) + acc * al


def grain(canvas, amount=4.0, seed=7):
    rng = np.random.default_rng(seed)
    h, w = canvas.shape[:2]
    n = rng.normal(0, amount, (h, w, 1)).astype(np.float32)
    n2 = rng.normal(0, amount * 0.6, (h, w, 1)).astype(np.float32)
    return canvas + n + n2


def vignette(canvas, strength=0.28):
    h, w = canvas.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    d = np.sqrt(((xx - cx) / cx) ** 2 * 0.62 + ((yy - cy) / cy) ** 2) / 1.35
    v = 1 - np.clip(d, 0, 1) ** 2 * strength
    return canvas * v[..., None]


def save(canvas, name, q=86):
    arr = np.clip(canvas, 0, 255).astype(np.uint8)
    p = os.path.join(OUT, name)
    Image.fromarray(arr).save(p, "JPEG", quality=q, optimize=True, progressive=True)
    return os.path.getsize(p)


def measure(path, rects):
    """rects: {label: (x,y,w,h)} -> 返回区域内平均亮度与 5 百分位亮度"""
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    lum = (0.2126 * a[:, :, 0] + 0.7152 * a[:, :, 1] + 0.0722 * a[:, :, 2]) / 255.0
    out = {}
    for k, (x, y, w, h) in rects.items():
        r = lum[y:y + h, x:x + w]
        out[k] = dict(mean=round(float(r.mean()), 3),
                      p05=round(float(np.percentile(r, 5)), 3),
                      p95=round(float(np.percentile(r, 95)), 3))
    return out


def contrast_ratio(rgb1, rgb2):
    def lin(c):
        c = c / 255.0
        return np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    def L(c):
        r, g, b = lin(np.array(c, dtype=np.float32))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    a, b = L(rgb1), L(rgb2)
    hi, lo = max(a, b), min(a, b)
    return round(float((hi + 0.05) / (lo + 0.05)), 2)


report = {}

# ---------------------------------------------------------------- 01 落地页
W, H = 1440, 2716
ph = duotone(load("fog-forest-dawn-01.jpg", W, 1180), (7, 9, 11), (255, 226, 190), gamma=0.92)
c = np.zeros((H, W, 3), dtype=np.float32)
c[:] = NIGHT
c[:1180] = ph
c = radial(c, W * 0.16, -80, 1500, 1150, ORANGE, 0.30)
c = radial(c, W * 0.80, 240, 520, 460, (255, 210, 170), 0.22)
c = radial(c, W * 0.50, 1180, 900, 420, TEAL, 0.12)
c = radial(c, W * 0.30, 2050, 700, 620, TERRA, 0.10)
c = vertical_scrim(c, [(0.00, (6, 8, 10), 0.42), (0.16, (6, 8, 10), 0.22),
                       (0.26, (6, 8, 10), 0.50), (0.36, (8, 10, 12), 0.72),
                       (0.44, (10, 12, 14), 0.96), (1.00, (10, 12, 14), 1.0)])
c = vignette(c, 0.30)
c = grain(c, 4.2, seed=11)
report["landing"] = dict(bytes=save(c, "bg-landing-1440x2716.jpg"),
                         zones=measure(os.path.join(OUT, "bg-landing-1440x2716.jpg"), {
                             "hero_title": (112, 620, 760, 200),
                             "hero_sub": (112, 900, 600, 40),
                             "hero_cta": (112, 1010, 300, 80),
                             "nav": (0, 0, 1440, 88)}))

# ---------------------------------------------------------------- 02 今天
W, H = 1440, 1024
c = np.zeros((H, W, 3), dtype=np.float32)
c[:] = PAPER
band = duotone(load("fog-lake-dawn-01.jpg", 620, H), (108, 100, 84), (255, 253, 246), gamma=0.95)
band = np.asarray(
    Image.fromarray(np.clip(band, 0, 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(18)), dtype=np.float32)
bx = np.arange(620, dtype=np.float32)
fade = np.clip((bx - 30) / 300.0, 0, 1)                     # 左侧淡入
ys = np.arange(H, dtype=np.float32) / H
vf = np.clip(np.minimum(ys, 1 - ys) / 0.12, 0, 1)           # 上下淡出
m = (fade[None, :] * vf[:, None] * 0.92)[..., None]
c[:, W - 620:, :] = c[:, W - 620:, :] * (1 - m) + band * m
c = radial(c, W * 0.10, -60, 1200, 900, (255, 236, 210), 0.42)
c = radial(c, W * 0.86, H * 0.30, 520, 420, TEAL, 0.07)
c = radial(c, 250, 700, 150, 130, (255, 255, 255), 0.55)
c = vignette(c, 0.10)
c = grain(c, 2.6, seed=23)
report["today"] = dict(bytes=save(c, "bg-today-1440x1024.jpg"),
                       zones=measure(os.path.join(OUT, "bg-today-1440x1024.jpg"), {
                           "score_num": (96, 300, 420, 240),
                           "state_word": (96, 556, 300, 40),
                           "cta": (96, 720, 300, 72),
                           "panel_right": (860, 200, 480, 600)}))

# ---------------------------------------------------------------- 04 结算
W, H = 1440, 1024
ph = duotone(load("light-shaft-window-01.jpg", W, H), (6, 8, 10), (255, 214, 176), gamma=1.0)
ph = np.asarray(Image.fromarray(np.clip(ph, 0, 255).astype(np.uint8)).filter(
    ImageFilter.GaussianBlur(5)), dtype=np.float32)
c = ph
c = radial(c, W * 0.74, H * 0.18, 900, 760, ORANGE, 0.26)
c = radial(c, W * 0.18, H * 0.86, 800, 620, TEAL, 0.14)
c = radial(c, W * 0.5, H * 0.5, 1400, 1000, (10, 12, 14), 0.16, mode="multiply")
c = radial(c, 300, 470, 700, 460, (7, 9, 11), 0.58, mode="multiply")
c[470:610, 96:900] = c[470:610, 96:900] * 0.62 + np.array([7, 9, 11], dtype=np.float32) * 0.38
c = vertical_scrim(c, [(0.0, (6, 8, 10), 0.30), (0.55, (6, 8, 10), 0.20), (1.0, (6, 8, 10), 0.72)])
c = vignette(c, 0.32)
c = grain(c, 3.8, seed=31)
report["settle"] = dict(bytes=save(c, "bg-settle-1440x1024.jpg"),
                        zones=measure(os.path.join(OUT, "bg-settle-1440x1024.jpg"), {
                            "title": (112, 300, 700, 160),
                            "honest": (112, 520, 760, 60),
                            "delta": (1120, 300, 200, 80),
                            "btn": (112, 760, 320, 72)}))

# ---------------------------------------------------------------- 08 移动
W, H = 390, 844
ph = duotone(load("fog-forest-vertical-01.jpg", W, H), (8, 11, 12), (255, 232, 204), gamma=0.95)
c = ph
c = radial(c, W * 0.24, H * 0.46, 480, 420, ORANGE, 0.26)
c = radial(c, W * 0.92, H * 0.34, 300, 280, (255, 210, 170), 0.14)
c = vertical_scrim(c, [(0.0, (7, 9, 11), 0.76), (0.22, (7, 9, 11), 0.54),
                       (0.42, (7, 9, 11), 0.16), (0.66, (7, 9, 11), 0.34),
                       (1.0, (7, 9, 11), 0.86)])
c = vignette(c, 0.26)
c = grain(c, 3.0, seed=41)
report["mobile"] = dict(bytes=save(c, "bg-mobile-390x844.jpg", q=88),
                        zones=measure(os.path.join(OUT, "bg-mobile-390x844.jpg"), {
                            "num": (24, 220, 200, 120),
                            "state": (24, 360, 180, 30),
                            "cta": (24, 620, 340, 64)}))

# ---------------------------------------------------------------- 09 分享卡
W, H = 368, 640
ph = duotone(load("water-ripple-macro-01.jpg", W, H), (10, 16, 18), (236, 246, 238), gamma=0.9)
c = ph
c = radial(c, W * 0.78, H * 0.16, 380, 320, LIME, 0.16)
c = radial(c, W * 0.18, H * 0.88, 340, 300, TERRA, 0.16)
c = vertical_scrim(c, [(0.0, (8, 12, 14), 0.38), (0.34, (8, 12, 14), 0.30),
                       (0.62, (8, 12, 14), 0.10), (1.0, (8, 12, 14), 0.78)])
c = vignette(c, 0.24)
c = grain(c, 3.2, seed=53)
report["share"] = dict(bytes=save(c, "bg-share-368x640.jpg", q=88),
                       zones=measure(os.path.join(OUT, "bg-share-368x640.jpg"), {
                           "word": (24, 180, 320, 100),
                           "foot": (24, 540, 320, 40)}))

# ---------------------------------------------------------------- 对比度核算
pairs = {
    "landing: 主标题 骨白 #EFE9DC on hero_title": ("hero", "landing", "hero_title", (239, 233, 220)),
    "landing: 副标题 #C9BFAC on hero_sub": ("hero", "landing", "hero_sub", (201, 191, 172)),
    "landing: CTA 深字 #121114 on #FF8F5A": ("cta", None, None, (18, 17, 20)),
    "today: 大数字 墨 #171512 on score_num": ("t", "today", "score_num", (23, 21, 18)),
    "today: 状态词 #5A554B on state_word": ("t", "today", "state_word", (90, 85, 75)),
    "settle: 标题 #EFE9DC on title": ("t", "settle", "title", (239, 233, 220)),
    "settle: 诚实声明 #C9BFAC on honest": ("t", "settle", "honest", (201, 191, 172)),
    "mobile: 数字 #EFE9DC on num": ("t", "mobile", "num", (239, 233, 220)),
    "share: 字 #EFE9DC on word": ("t", "share", "word", (239, 233, 220)),
}
checks = []
for label, (_, scr, zone, fg) in pairs.items():
    if scr is None:
        checks.append((label, contrast_ratio((255, 143, 90), fg), "面板 #FF8F5A"))
        continue
    z = report[scr]["zones"][zone]
    # 用 p05/p95 最坏情况估算底色（浅字取最亮区，深字取最暗区）
    v = z["p95"] if sum(fg) / 3 > 128 else z["p05"]
    bg = tuple(int(round(v * 255)) for _ in range(3))
    checks.append((label, contrast_ratio(bg, fg), f"底≈{bg} (p{'95' if sum(fg)/3>128 else '05'}={v})"))

print(json.dumps({"files": report, "contrast": checks}, ensure_ascii=False, indent=1))

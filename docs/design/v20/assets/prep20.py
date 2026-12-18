#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v20 素材预处理：从 v17 已验证素材库裁到 v20 版位尺寸，生成 deep 变体与烘焙玻璃底。
只做确定性的几何与调色，不重新下载（Commons 有速率限制）。
"""
import io, os
from PIL import Image, ImageFilter, ImageEnhance

ROOT = os.path.dirname(os.path.abspath(__file__))
V17 = os.path.join(ROOT, "..", "..", "v17", "assets", "plate")
OUT = ROOT  # assets/ 本身

# slot -> (源文件, 目标宽, 目标高, 裁切锚点(0-1), 是否 deep)
SLOTS = [
    ("00-cover",     "plate-glass-3.jpg",  1440, 900, (0.50, 0.54)),
    ("01-landing",   "plate-band-1.jpg",   1440, 900, (0.50, 0.50)),
    ("02-today",     "plate-hero-1.jpg",    720, 900, (0.50, 0.46)),
    ("03-trend",     "plate-band-3.jpg",   1440, 900, (0.62, 0.48)),
    ("04-evidence",  "plate-card-1.jpg",    900, 900, (0.50, 0.50)),
    ("05-ai",        "plate-hero-2.jpg",   1440, 900, (0.50, 0.55)),
    ("07-mobile",    "plate-glass-2.jpg",   390,  844, (0.56, 0.42)),
    ("08-switch",    "plate-band-2.jpg",   1440, 900, (0.40, 0.50)),
    ("11-train",     "plate-card-1.jpg",   1440,  900, (0.44, 0.52)),
    ("12-flanker",   "plate-texture-1.jpg",1440, 620, (0.50, 0.50)),
    ("13-nback",     "plate-glass-1.jpg",  1440, 900, (0.50, 0.52)),
    ("14-settle",    "plate-glass-2.jpg",   900, 900, (0.50, 0.50)),
    ("15-effects",   "plate-texture-1.jpg",1440, 900, (0.30, 0.50)),
]


def sal_crop(im, tw, th, anchor=(0.5, 0.5)):
    """按目标比例取窗，窗口位置由梯度能量决定（找不到就落回 anchor）。"""
    W, H = im.size
    want = tw / float(th)
    if W / float(H) > want:            # 源更宽 → 裁宽
        cw, ch = int(round(H * want)), H
    else:
        cw, ch = W, int(round(W / want))
    cw, ch = min(cw, W), min(ch, H)
    g = im.convert("L").resize((160, 160))
    import numpy as np
    a = np.asarray(g).astype("float32")
    gy, gx = np.gradient(a)
    e = np.abs(gx) + np.abs(gy)
    # 160x160 上的滑窗，窗大小按比例
    ww = max(8, int(160 * cw / float(W)))
    wh = max(8, int(160 * ch / float(H)))
    best, bx, by = -1.0, None, None
    for y in range(0, 161 - wh, 6):
        for x in range(0, 161 - ww, 6):
            s = float(e[y:y + wh, x:x + ww].mean())
            if s > best:
                best, bx, by = s, x, y
    if bx is None:
        bx, by = int((160 - ww) * anchor[0]), int((160 - wh) * anchor[1])
    x0 = int(round(bx / 160.0 * W)); y0 = int(round(by / 160.0 * H))
    x0 = max(0, min(W - cw, x0)); y0 = max(0, min(H - ch, y0))
    box = (x0, y0, x0 + cw, y0 + ch)
    out = im.crop(box).resize((tw, th), Image.LANCZOS)
    cover = (cw * ch) / float(W * H)
    return out, box, cover


def save_jpg(im, path, q=84):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.convert("RGB").save(path, "JPEG", quality=q, optimize=True, progressive=True)
    return os.path.getsize(path)


def bake_glass(src_path, dst_path):
    """烘焙磨砂：1/8 缩 → GaussianBlur(3.2) → 放大回原尺寸 → 亮度 +6%。"""
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    small = im.resize((max(1, w // 8), max(1, h // 8)), Image.BILINEAR)
    small = small.filter(ImageFilter.GaussianBlur(3.2))
    big = small.resize((w, h), Image.BILINEAR)
    big = ImageEnhance.Brightness(big).enhance(1.06)
    return save_jpg(big, dst_path, 80)


def main():
    rows = []
    for slot, src, tw, th, anchor in SLOTS:
        sp = os.path.join(V17, src)
        if not os.path.exists(sp):
            print("MISS", src); continue
        im = Image.open(sp)
        out, box, cover = sal_crop(im, tw, th, anchor)
        dst = os.path.join(OUT, "plate", "plate-%s.jpg" % slot)
        b1 = save_jpg(out, dst)
        # deep 变体：整体压暗到 62%，给「照片藏在暗处」的版位用
        deep = ImageEnhance.Brightness(out).enhance(0.62)
        deep = ImageEnhance.Color(deep).enhance(0.86)
        dst2 = os.path.join(OUT, "plate", "plate-%s-deep.jpg" % slot)
        b2 = save_jpg(deep, dst2, 82)
        # 烘焙玻璃
        gp = os.path.join(OUT, "glass", "plate-%s-glass.jpg" % slot)
        b3 = bake_glass(dst, gp)
        rows.append((slot, src, "%dx%d" % (tw, th), "%.0f%%" % (cover * 100),
                     box, b1 // 1024, b2 // 1024, b3 // 1024))
    w = max(len(r[0]) for r in rows)
    print("%-*s %-22s %-10s %-5s %-24s %8s" % (w, "slot", "src", "size", "cover", "cropbox", "KB"))
    for r in rows:
        print("%-*s %-22s %-10s %-5s %-24s %8s" % (w, r[0], r[1], r[2], r[3], str(r[4]), "%d/%d/%d" % r[5:8]))
    print("total KB plate %d" % sum(r[5] for r in rows))


if __name__ == "__main__":
    main()

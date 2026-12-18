# -*- coding: utf-8 -*-
"""玻璃「烘焙方案」生成器 + 保真度验收。

思路：真玻璃 = 采样底面 + 模糊 + 提亮 + 极薄高光边。
backdrop-filter 把这四步放在合成器里每帧重算；
烘焙方案把它做成一张静态位图，运行时 0 成本、导出必然保真。

本脚本给出可直接复制的参数，并实测「廉价管线（1/8 降采样再模糊）」
与「全分辨率高斯」的视觉差，证明参数够用。

用法:
  python docs/design/v17/scripts/glass_bake.py \
      --src docs/web/assets/fog-poster.jpg --w 1200 --h 96 --blur 26 --out /tmp/glass_strip
"""
import argparse
import os
import time

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

# ---------------- 推荐参数（评审正文引用这张表） ----------------
PARAMS = {
    "downscale": 8,        # 先 1/8 降采样：模糊成本 ∝ 像素数，1/8 → 1/64
    "blur_frac": 1.0,      # 在小图上的半径 = blur_px / downscale
    "brightness": 1.06,    # 亮度抬升 +6%（玻璃比底色亮）
    "contrast": 0.92,      # 对比度 -8%（玻璃压平明暗）
    "saturation": 1.08,    # 饱和度 +8%（饱和提亮是玻璃的"湿"感）
    "veil_top": 0.10,      # 顶部白纱 rgba(255,252,246,.10)
    "veil_bot": 0.16,      # 底部白纱 .16
    "edge_alpha": 0.42,    # 顶部 1px 高光边
    "edge_px": 1,
}


def bake(src, w, h, blur_px, rect=None):
    """返回烘焙后的位图（RGB），以及中间统计。"""
    im = Image.open(src).convert("RGB")
    if rect:  # 从源图里取一块作为"底面"
        x, y, rw, rh = rect
        im = im.crop((int(x * im.width), int(y * im.height),
                      int((x + rw) * im.width), int((y + rh) * im.height)))
    im = im.resize((w, h), Image.LANCZOS)

    ds = PARAMS["downscale"]
    small = im.resize((max(2, w // ds), max(2, h // ds)), Image.LANCZOS)
    t0 = time.perf_counter()
    small = small.filter(ImageFilter.GaussianBlur(blur_px / ds * PARAMS["blur_frac"]))
    t1 = time.perf_counter()
    soft = small.resize((w, h), Image.LANCZOS)          # 升采样把模糊"放大"回 26px 观感

    soft = ImageEnhance.Brightness(soft).enhance(PARAMS["brightness"])
    soft = ImageEnhance.Contrast(soft).enhance(PARAMS["contrast"])
    soft = ImageEnhance.Color(soft).enhance(PARAMS["saturation"])

    # 白纱渐变（替掉 backdrop-filter 那层 rgba 白）
    arr = np.asarray(soft).astype(np.float32)
    veil = np.linspace(PARAMS["veil_top"], PARAMS["veil_bot"], h)[:, None, None]
    arr = arr * (1 - veil) + np.float32([255, 252, 246]) * veil
    # 顶部 1px 高光边
    arr[: PARAMS["edge_px"]] = arr[: PARAMS["edge_px"]] * (1 - PARAMS["edge_alpha"]) \
        + np.float32([255, 255, 255]) * PARAMS["edge_alpha"]
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    dt = (t1 - t0) * 1000
    return out, dt


def reference(src, w, h, blur_px, rect=None):
    """全分辨率高斯 = 真玻璃的"金标准"，用来算廉价管线的误差。"""
    im = Image.open(src).convert("RGB")
    if rect:
        x, y, rw, rh = rect
        im = im.crop((int(x * im.width), int(y * im.height),
                      int((x + rw) * im.width), int((y + rh) * im.height)))
    im = im.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur_px))
    arr = np.asarray(im).astype(np.float32)
    veil = np.linspace(PARAMS["veil_top"], PARAMS["veil_bot"], h)[:, None, None]
    arr = arr * (1 - veil) + np.float32([255, 252, 246]) * veil
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def lum(im):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    return float(0.2126 * a[..., 0].mean() + 0.7152 * a[..., 1].mean() + 0.0722 * a[..., 2].mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="docs/web/assets/fog-poster.jpg")
    ap.add_argument("--w", type=int, default=1200)
    ap.add_argument("--h", type=int, default=96)
    ap.add_argument("--blur", type=float, default=26)
    ap.add_argument("--rect", default="0.0,0.62,1.0,0.30",
                    help="x,y,w,h 归一化：从源图哪里取底面")
    ap.add_argument("--out", default="build/glass_strip")
    args = ap.parse_args()

    rect = tuple(float(v) for v in args.rect.split(","))
    t_start = time.perf_counter()
    img, blur_ms = bake(args.src, args.w, args.h, args.blur, rect)
    total_ms = (time.perf_counter() - t_start) * 1000
    ref = reference(args.src, args.w, args.h, args.blur, rect)

    # 误差：与全分辨率高斯的逐通道平均绝对误差（跳过顶部 1px 高光边，参考图没有它）
    a = np.asarray(img).astype(np.int16)[PARAMS["edge_px"]:]
    b = np.asarray(ref).astype(np.int16)[PARAMS["edge_px"]:]
    mae = float(np.abs(a - b).mean())
    p99 = float(np.percentile(np.abs(a - b), 99))

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    png = args.out + ".png"
    webp = args.out + ".webp"
    img.save(png, optimize=True)
    img.save(webp, quality=82, method=6)

    # 提亮量要对"同一块底面"算：裁剪+缩放到目标尺寸，不做任何处理
    base = Image.open(args.src).convert("RGB")
    if rect:
        x, y, rw, rh = rect
        base = base.crop((int(x * base.width), int(y * base.height),
                          int((x + rw) * base.width), int((y + rh) * base.height)))
    base = base.resize((args.w, args.h), Image.LANCZOS)
    src_l = lum(base)
    print("src            %s  rect=%s" % (args.src, args.rect))
    print("out            %s  (%d KB) / %s (%d KB)"
          % (png, os.path.getsize(png) // 1024, webp, os.path.getsize(webp) // 1024))
    print("size           %dx%d  blur=%.1fpx  downscale=1/%d"
          % (args.w, args.h, args.blur, PARAMS["downscale"]))
    print("blur_cost      %.1fms（1/8 降采样后模糊）  total=%.1fms" % (blur_ms, total_ms))
    print("fidelity       MAE=%.2f/255  P99=%.0f/255（对全分辨率高斯，去掉顶部高光边）" % (mae, p99))
    print("luminance      base=%.1f -> baked=%.1f  (%+.1f，玻璃提亮 %.0f%%)"
          % (src_l, lum(img), lum(img) - src_l, 100 * (lum(img) / src_l - 1)))


if __name__ == "__main__":
    main()
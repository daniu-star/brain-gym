# -*- coding: utf-8 -*-
"""把 03-trend 底图里**烘焙死的示例折线**擦掉，只留下没有折线的底色。

为什么要擦：趋势图必须画用户自己的线。示例线如果烘在底图里，
「还没测过」的时候页面上会凭空出现一条假走势 —— 那是产品红线（不能拿示例冒充数据）。

擦法不是「涂黑」：那会让整块图表区变成一个平色块，和周围的雾、光晕断开。
这里按列取**纵向最小值**（±18px 窗口）重建「这条线不存在时的底色」，
再叠一层轻微的暖色补回被最小值抹掉的辉光。最小值滤掉的是细亮线，
保留的是缓变的带子 —— 所以擦完看不出来被擦过。

用法：python tools/erase_trend.py [--in x.webp] [--out y.webp]
"""
from __future__ import annotations

import os
import sys

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "apps", "web", "assets", "bg", "03-trend.webp")
DST = os.path.join(ROOT, "apps", "web", "assets", "bg", "03-trend.webp")

# 折线所在的矩形（含辉光）。由实测确定：线在 y≈549..803 之间，
# 左边从 x≈120 起、右边到 x≈1320。上下各留 40px 吃掉 drop-shadow。
BAND = (110, 470, 1340, 830)   # left, top, right, bottom


def erase(im: Image.Image) -> Image.Image:
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    h, w, _ = a.shape
    x0, y0, x1, y1 = BAND
    x1 = min(x1, w)
    y1 = min(y1, h)

    out = a.copy()
    win = 18
    for x in range(x0, x1):
        col = a[y0:y1, x, :]                       # (n, 3)
        n = col.shape[0]
        # 纵向滑动最小值：细亮线被抹掉，缓变底色留下
        pad = np.pad(col, ((win, win), (0, 0)), mode="edge")
        mins = np.stack([pad[i:i + n] for i in range(2 * win + 1)], 0).min(0)
        # 平滑一下，避免最小值造成的锯齿
        smooth = np.stack([np.pad(mins, ((win, win), (0, 0)), mode="edge")[i:i + n]
                           for i in range(2 * win + 1)], 0).mean(0)
        # 补一点辉光：原图比重建亮的那些像素，按 22% 加回去（不是线，是雾）
        glow = np.clip(col - smooth, 0, None) * 0.22
        out[y0:y1, x, :] = smooth + glow

    # 边缘羽化：上下各 30px 与原图线性混合，避免出现一条硬边
    feather = 30
    for i in range(feather):
        t = i / feather
        yy = y0 + i
        out[yy, x0:x1, :] = a[yy, x0:x1, :] * (1 - t) + out[yy, x0:x1, :] * t
        yy2 = y1 - 1 - i
        if yy2 > y0:
            out[yy2, x0:x1, :] = a[yy2, x0:x1, :] * (1 - t) + out[yy2, x0:x1, :] * t
    for i in range(20):
        t = i / 20
        xx = x0 + i
        out[y0:y1, xx, :] = a[y0:y1, xx, :] * (1 - t) + out[y0:y1, xx, :] * t
        xx2 = x1 - 1 - i
        if xx2 > x0:
            out[y0:y1, xx2, :] = a[y0:y1, xx2, :] * (1 - t) + out[y0:y1, xx2, :] * t

    rgb = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
    return rgb.filter(ImageFilter.GaussianBlur(0.6))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src, dst = SRC, DST
    args = sys.argv[1:]
    if "--in" in args:
        src = args[args.index("--in") + 1]
    if "--out" in args:
        dst = args[args.index("--out") + 1]

    im = Image.open(src).convert("RGB")
    before = np.asarray(im).astype(np.float32).mean(2)
    out = erase(im)
    after = np.asarray(out).astype(np.float32).mean(2)

    x0, y0, x1, y1 = BAND
    b, c = before[y0:y1, x0:x1], after[y0:y1, x0:x1]
    print(f"源 {src}")
    print(f"图表区亮度：擦前 max {b.max():.0f} / p99 {np.percentile(b, 99):.0f}"
          f" → 擦后 max {c.max():.0f} / p99 {np.percentile(c, 99):.0f}")
    print(f"整图平均亮度：{before.mean():.2f} → {after.mean():.2f}")
    out.save(dst, "WEBP", quality=88, method=6)
    print(f"写出 {dst}（{os.path.getsize(dst)} B）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

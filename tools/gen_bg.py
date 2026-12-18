# -*- coding: utf-8 -*-
"""从 Ardot 页 66:1 的**背景帧**生成前端底图（唯一真源是设计稿，不是旧 flat/bg）。

为什么要这一步：`flat/bg/*.png` 是改造之前的底图；后来在 Ardot 里换了帧、改了尺寸、
重画了 n-back / Flanker 的图形层。前端要与设计稿逐像素对齐，就必须直接拿**帧导出**。

用法：
    python tools/gen_bg.py            # 读取 C:/tmp/v20/frame/*.png
    python tools/gen_bg.py --dir D:/somewhere
"""
from __future__ import annotations

import glob
import io
import os
import sys

Q = int(__import__("os").environ.get("BG_Q", "82"))

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "apps", "web", "assets", "bg")

# Ardot 背景帧 id -> 屏名
FRAME_TO_SCREEN = {
    "74:17": "00-cover",
    "74:18": "02-today",
    "74:19": "03-trend",
    "74:20": "05-ai",
    "74:21": "08-switch",
    "74:22": "11-train",
    "74:23": "13-nback",
    "74:24": "12-flanker",
    "74:25": "14-settle",
    "74:26": "07-mobile",
}
# 01-landing 由两帧竖向拼合：74:16(1440×1290) + 79:7(1440×720)
LANDING_PARTS = ("74:16", "79:7")


def load(dirpath: str, fid: str) -> Image.Image:
    p = os.path.join(dirpath, fid.replace(":", "_") + ".png")
    if not os.path.exists(p):
        raise SystemExit(f"缺少帧导出文件：{p}")
    return Image.open(p).convert("RGB")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    dirpath = "C:/tmp/v20/frame"
    if "--dir" in args:
        dirpath = args[args.index("--dir") + 1]
    os.makedirs(OUT, exist_ok=True)

    for fid, name in FRAME_TO_SCREEN.items():
        im = load(dirpath, fid)
        dst = os.path.join(OUT, name + ".webp")
        im.save(dst, "WEBP", quality=Q, method=6)
        print(f"{name:<12} {im.width}x{im.height}  ← {fid}")

    a = load(dirpath, LANDING_PARTS[0])
    b = load(dirpath, LANDING_PARTS[1])
    if a.width != b.width:
        raise SystemExit("落地页两帧宽度不一致")
    canvas = Image.new("RGB", (a.width, a.height + b.height))
    canvas.paste(a, (0, 0))
    canvas.paste(b, (0, a.height))
    dst = os.path.join(OUT, "01-landing.webp")
    canvas.save(dst, "WEBP", quality=Q, method=6)
    print(f"{'01-landing':<12} {canvas.width}x{canvas.height}  ← {LANDING_PARTS[0]}+{LANDING_PARTS[1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

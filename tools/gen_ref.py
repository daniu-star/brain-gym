# -*- coding: utf-8 -*-
"""从 Ardot 页 66:1 的整板导出图生成逐屏「定稿」参考图。

整板 = 6060×3580（含 76:1 底板 -60 外边距），裁切坐标要 +60 偏移。
栅格（看板坐标）：
    01-landing(0,0,1440×2010)          手机 07-mobile(512,2313,390×844)
    行1 y=0    : 00-cover(1500,0) 02-today(3000,0) 03-trend(4500,0)
    行2 y=1280 : 05-ai(1500) 08-switch(3000) 11-train(4500)
    行3 y=2560 : 13-nback(1500) 12-flanker(3000) 14-settle(4500)

用法：
    python tools/gen_ref.py C:/tmp/v20/board_x.png
"""
from __future__ import annotations

import os
import sys

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "apps", "web", "assets", "ref")
PAD = 60  # 底板 -60 外边距

BOXES = {
    "01-landing": (0, 0, 1440, 2010),
    "00-cover": (1500, 0, 1440, 900),
    "02-today": (3000, 0, 1440, 900),
    "03-trend": (4500, 0, 1440, 900),
    "05-ai": (1500, 1280, 1440, 900),
    "08-switch": (3000, 1280, 1440, 900),
    "11-train": (4500, 1280, 1440, 900),
    "13-nback": (1500, 2560, 1440, 900),
    "12-flanker": (3000, 2560, 1440, 900),
    "14-settle": (4500, 2560, 1440, 900),
    "07-mobile": (512, 2313, 390, 844),
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        raise SystemExit("用法: python tools/gen_ref.py <整板导出.png>")
    src = Image.open(sys.argv[1]).convert("RGB")
    os.makedirs(OUT, exist_ok=True)
    for name, (x, y, w, h) in BOXES.items():
        box = (x + PAD, y + PAD, x + PAD + w, y + PAD + h)
        if box[2] > src.width or box[3] > src.height:
            print(f"{name:<12} 超出整板范围 {src.size}，跳过")
            continue
        src.crop(box).save(os.path.join(OUT, name + ".png"))
        print(f"{name:<12} ← {box}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

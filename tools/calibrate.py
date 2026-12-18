# -*- coding: utf-8 -*-
"""像素校准：找出每个文本节点在「实现截图」与「设计定稿」之间的位移差。

原理：同一段文字，浏览器与 Ardot 的基线模型不同，会产生 ±2–8px 的垂直偏差。
对每个节点，取它在设计稿里的文字墨迹区域，在实现截图里搜索最佳 (dx,dy)，
把结果写回 layout.js 的 `dx/dy` 字段（渲染器会作为 translate 应用）。

用法：
    python tools/calibrate.py 02-today
    python tools/calibrate.py all
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REF_DIR = os.path.join(ROOT, "apps", "web", "assets", "ref")
BG_DIR = os.path.join(ROOT, "apps", "web", "assets", "bg")
LAYOUT = os.path.join(ROOT, "apps", "web", "src", "core", "layout.js")
SHOT_DIR = os.environ.get("VIS_OUT", "C:/tmp/v20/vis")

SEARCH = 6  # 最大搜索位移（再大就不是基线差，而是错位）


def load_layout() -> dict:
    src = io.open(LAYOUT, encoding="utf-8").read()
    m = re.search(r"export const SCREENS = (\{.*?\});\n", src, re.S)
    if not m:
        raise SystemExit("layout.js 里找不到 SCREENS")
    return json.loads(m.group(1))


def save_layout(screens: dict) -> None:
    body = json.dumps(screens, ensure_ascii=False, indent=0, separators=(",", ":"))
    js = (
        "// 由 tools/gen_layout.py 从 Ardot 页 66:1 生成，勿手改。\n"
        "// 每条 = 一个可独立编辑的文本节点：位置/字号/行高/颜色/字体/对齐全部来自设计稿。\n"
        "// dx/dy = 与设计定稿做像素校准得到的位移（浏览器与 Ardot 基线模型差异）。\n"
        f"export const SCREENS = {body};\n\n"
        "export const screen = (name) => SCREENS[name] ?? [];\n"
        "export const node = (name, id) => screen(name).find((n) => n.id === id) ?? null;\n"
        "export default SCREENS;\n"
    )
    io.open(LAYOUT, "w", encoding="utf-8").write(js)


def ink(img: np.ndarray, bg: np.ndarray) -> np.ndarray:
    return np.abs(img - bg).mean(axis=2)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    layout = load_layout()
    targets = list(layout) if (not args or args == ["all"]) else args

    total = 0
    for name in targets:
        ref_p = os.path.join(REF_DIR, name + ".png")
        bg_p = os.path.join(BG_DIR, name + ".webp")
        shot_p = os.path.join(SHOT_DIR, name + "_impl.png")
        if not all(os.path.exists(p) for p in (ref_p, bg_p, shot_p)):
            print(f"{name:<12} 缺文件，跳过")
            continue
        ref = np.asarray(Image.open(ref_p).convert("RGB"), dtype=np.float32)
        bg = np.asarray(Image.open(bg_p).convert("RGB").resize((ref.shape[1], ref.shape[0])),
                        dtype=np.float32)
        impl = np.asarray(Image.open(shot_p).convert("RGB"), dtype=np.float32)
        h, w = ref.shape[:2]
        impl = impl[:h, :w]
        R = ink(ref, bg)
        I = ink(impl, bg)

        moved = 0
        for n in layout[name]:
            x0 = max(0, int(n["x"]) - 2)
            y0 = max(0, int(n["y"]) - 2)
            x1 = min(w, int(n["x"] + n["w"]) + 2)
            y1 = min(h, int(n["y"] + n["h"]) + 2)
            patch = R[y0:y1, x0:x1]
            if patch.size == 0 or (patch > 28).sum() < 40:
                continue  # 这一小块没墨迹（可能是空格/被删的），跳过
            best = None
            for dy in range(-SEARCH, SEARCH + 1):
                for dx in range(-SEARCH, SEARCH + 1):
                    yy0, yy1 = y0 + dy, y1 + dy
                    xx0, xx1 = x0 + dx, x1 + dx
                    if yy0 < 0 or xx0 < 0 or yy1 > h or xx1 > w:
                        continue
                    cand = I[yy0:yy1, xx0:xx1]
                    err = float(np.abs(cand - patch).mean())
                    if best is None or err < best[0]:
                        best = (err, dx, dy)
            if best is None:
                continue
            err, dx, dy = best
            base = float(np.abs(I[y0:y1, x0:x1] - patch).mean())
            # 只接受「确实有改善」的位移
            # 只在「确实明显更好」时才接受位移，避免把噪声当校准
            if (dx or dy) and err < base * 0.92:
                n["dx"], n["dy"] = int(dx), int(dy)
                moved += 1
        total += moved
        print(f"{name:<12} 校准 {moved} 个节点")

    save_layout(layout)
    print(f"合计校准 {total} 个节点，已写回 layout.js")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

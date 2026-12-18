# -*- coding: utf-8 -*-
"""把 Ardot 页 66:1 的 TEXT 节点导成前端 layout 数据。

用法：
    curl -s -o /tmp/rd.jsonl "<batch_read 返回的 jsonl url>"
    python tools/gen_layout.py C:/tmp/v20/rd2.jsonl

输出：apps/web/src/core/layout.js
    export const SCREENS = { "02-today": [{ id, t, x, y, w, h, s, lh, c, f, ww, a, v }] }

约定：
- x/y/w/h 是**相对单屏左上角**的设计像素
- s=font-size, lh=line-height（px，来自 Ardot，可能为 "auto"）, c=颜色 hex,
  f=字体族（sans/serif/mono）, ww=字重, a=水平对齐（left/center/right）, v=竖排
"""
from __future__ import annotations

import io
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "apps", "web", "src", "core", "layout.js")

# 屏幕在看板上的左上角（未含 -60 外边距）
SCREENS = {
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

# 竖排节点（Ardot 里用 writingMode: vertical-rl，batch_read 不返回该属性，按 id 维护）
VERTICAL_IDS = {"66:7"}

FAMILY = {
    "Noto Sans SC": "sans",
    "Noto Serif SC": "serif",
    "IBM Plex Mono": "mono",
}

WEIGHT = {
    "Regular": 400,
    "Medium": 500,
    "SemiBold": 600,
    "Bold": 700,
}


def hexof(fill) -> str:
    c = fill.get("color") or {}
    r, g, b = c.get("r", 0), c.get("g", 0), c.get("b", 0)
    a = fill.get("opacity", 1)
    r_, g_, b_ = (round(v * 255) for v in (r, g, b))
    if a < 1:
        return f"rgba({r_},{g_},{b_},{round(a, 3)})"
    return f"#{r_:02X}{g_:02X}{b_:02X}"


SIZE_LADDER = (176, 96, 44, 26, 17, 15)
LH_MIN = 1.06   # 行高下限（em）：低于此行盒装不下 CJK 字身，字墨会挤出盒外
LH_MAX = 2.20   # 行高上限（em）：再大就是「两行之间空出一块」的排版事故


def normalize(screens: dict) -> None:
    """把设计稿的「字墨位置」换算成 CSS 的「行盒位置」。

    设计稿（Ardot）的文本框高度恒等于 lineHeight，字墨在盒内垂直居中；
    CSS 里 .tx 是块级行盒，行盒贴盒顶、字墨在行盒内居中。
    所以只要 lineHeight 与设计稿高度不一致，字墨就相对设计稿上下偏移。
    这里做三件事，都是排版归一、不改设计意图：
      1. 字号吸附到设计系统 6 档（176/96/44/26/17/15），杀掉 110 这类散档；
      2. 同屏同时出现 15 与 17 时把 17 并到 15（相差 13% 不是层级差，是噪声）；
      3. 行高低于 1.06em 时抬到 1.06em，并把 y 上移 Δ/2 抵消行盒变高的下坠，
         保证字墨仍落在设计稿的位置。
    """
    printed: dict = {}
    for name, nodes in screens.items():
        board_w = SCREENS[name][2]
        present = {n["s"] for n in nodes}
        merge_17 = 15 in present and 17 in present
        for n in nodes:
            s = n["s"]
            if not isinstance(s, (int, float)):
                continue
            # 1) 字号吸附
            if s not in SIZE_LADDER:
                n["s"] = min(SIZE_LADDER, key=lambda v: (abs(v - s), -v))
                printed.setdefault("snap", []).append(f'{n["id"]} {s}->{n["s"]}')
            # 2) 15/17 并存 → 17 并到 15
            if merge_17 and n["s"] == 17:
                n["s"] = 15
                printed.setdefault("merge", []).append(n["id"])
            # 3) 行高下限（竖排节点行盒沿 x 方向，跳过）
            lh = n["lh"]
            if not isinstance(lh, (int, float)) or lh <= 0:
                continue
            floor = int(math.floor(n["s"] * LH_MIN + 0.5))
            # 多行盒（设计稿高度明显大于一格行高）用 1.15em 下限：
            # 行距小于 1.15em 时两行 CJK 字的字身会互相碰到。
            multiline = n["h"] > lh * 1.2 + 2
            if multiline:
                floor = max(floor, int(math.ceil(n["s"] * 1.15)))
            if lh < floor:
                d = floor - lh
                lines = max(2, int(math.floor(n["h"] / lh + 0.5)))
                n["lh"] = floor
                n["y"] = int(math.floor(n["y"] - (d * lines) / 2 + 0.5))
                printed.setdefault("lh", []).append(f'{n["id"]} {lh}->{floor}')
            elif lh > n["s"] * LH_MAX:
                n["lh"] = int(math.floor(n["s"] * LH_MAX + 0.5))
                printed.setdefault("lhmax", []).append(f'{n["id"]} {lh}->{n["lh"]}')

            # 4) 估算自然字宽：设计稿里的 width 是「行内盒宽」，不是整段可容宽。
            t = n.get("t") or ""
            nat = sum(n["s"] * (1.0 if ord(ch) > 0x2E80 else 0.62) for ch in t)
            # 6) 宽度只在「估算放不下、且盒子右缘已顶到画板」时才放宽。
            #    实测：按估算整体放宽会把居中的文字整体推走（00-cover/07-mobile 的
            #    排版 MAE 从 1.4/1.8 涨到 2.3），因为估算的 0.62em 偏保守。
            #    真正的溢出由 type 门禁的 T7（Range 实测墨宽）兜底，这里只做兜底兜不住的那点。
            need_w = int(math.ceil(n["s"] * 1.45)) if n.get("v") else int(math.ceil(nat)) + 2
            if need_w > n["w"] and (len(t) <= 2 or n["x"] + n["w"] >= board_w - 1):
                n["w"] = max(n["w"], min(need_w, board_w - n["x"]))
                printed.setdefault("width", []).append(f'{n["id"]} {need_w}')
            # 6) 单行盒过高的（设计稿折成两行、现在一行放得下）→ 收成一行并居中，
            #    否则字会贴在设计稿两行盒的上半行（实测偏上 50px）。
            if not n.get("v") and nat <= n["w"] and n["h"] > n["lh"] * 1.5 + 2:
                d = n["h"] - n["lh"]
                n["y"] += int(math.floor(d / 2 + 0.5))
                n["h"] = n["lh"]
                printed.setdefault("unwrap", []).append(n["id"])
            # 7) 夹在画板内（07-mobile 的「12.10 周四」x=295 w=100 会跑到 395 > 390）
            if n["x"] + n["w"] > board_w:
                n["x"] = max(0, board_w - n["w"])
                printed.setdefault("clamp", []).append(n["id"])
            # 8) 列线吸附：设计的实际问题不是「没有栅格」，而是右栏左缘散成了 23 个 x
            #    （760/820/849/920/973/1000/1059/1062/1105/1152/1156/1160/1164/1187/1200/
            #    1226/1240/1250/1260/1264/1282/1290/1302/1322）。
            #    做法不是发明一套 12 列，而是把设计里**本来就重复出现的主列线**
            #    钉成三条：左栏 100、中栏 760、右栏 1156，右对齐内容收右缘 1340。
            #    只在 ±10px 内吸附（位移 ≤10px，不会造成碰撞，也不会把居中文字推走）。
            # 只对 1440 宽的桌面板做列线吸附：手机板 390 宽，100/760/1156 三条线没有意义。
            if not n.get("v") and board_w >= 1000:
                x = n["x"]
                for line in (100, 760, 1156):
                    if abs(x - line) <= 6 and x != line:
                        n["x"] = line
                        printed.setdefault("col", []).append(f'{n["id"]} {x}->{line}')
                        break
                # 右对齐：右缘 1340（=1440-100），只在 ±10 内
                r = n["x"] + n["w"]
                if abs(r - 1340) <= 10 and r != 1340 and n["x"] > 700:
                    n["x"] = 1340 - n["w"]
                    printed.setdefault("colright", []).append(f'{n["id"]} {r}->1340')
    for k, v in printed.items():
        print(f"[normalize {k}] {len(v)}: " + ", ".join(v[:8]) + (" ..." if len(v) > 8 else ""))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    src = sys.argv[1] if len(sys.argv) > 1 else "C:/tmp/v20/rd2.jsonl"
    nodes = []
    with io.open(src, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or not line.startswith("{"):
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            if o.get("type") == "TEXT":
                nodes.append(o)

    screens = {name: [] for name in SCREENS}
    for n in nodes:
        cx = n["x"] + n.get("width", 0) / 2
        cy = n["y"] + n.get("height", 0) / 2
        for name, (sx, sy, sw, sh) in SCREENS.items():
            if sx <= cx <= sx + sw and sy <= cy <= sy + sh:
                lh = n.get("lineHeight")
                lh = lh.get("value") if isinstance(lh, dict) else lh
                fill = (n.get("fills") or [{}])[0]
                fn = n.get("fontName") or {}
                screens[name].append({
                    "id": n["id"],
                    "t": n["characters"],
                    "x": int(math.floor(n["x"] - sx + 0.5)),
                    "y": int(math.floor(n["y"] - sy + 0.5)),
                    # 宽度夹到屏宽：设计稿里有几行居中文字写成 1446（画板 1440 + 6），
                    # 前端不需要那 6px 余量，夹住可避免「出界」误报。
                    "w": int(math.floor(min(n.get("width", 0), sw) + 0.5)),
                    "h": int(math.floor(n.get("height", 0) + 0.5)),
                    "s": n.get("fontSize"),
                    "lh": int(math.floor(lh + 0.5)) if isinstance(lh, (int, float)) else None,
                    "c": hexof(fill),
                    "f": FAMILY.get(fn.get("family", ""), "sans"),
                    "ww": WEIGHT.get(fn.get("style", "Regular"), 400),
                    "a": "center" if n.get("textAlignHorizontal") == "CENTER"
                    else "right" if n.get("textAlignHorizontal") == "RIGHT" else "left",
                    **({"v": 1} if n["id"] in VERTICAL_IDS else {}),
                })
                break

    normalize(screens)

    for name in screens:
        screens[name].sort(key=lambda d: (d["y"], d["x"]))

    body = json.dumps(screens, ensure_ascii=False, indent=0, separators=(",", ":"))
    js = (
        "// 由 tools/gen_layout.py 从 Ardot 页 66:1 生成，勿手改。\n"
        "// 每条 = 一个可独立编辑的文本节点：位置/字号/行高/颜色/字体/对齐全部来自设计稿。\n"
        f"export const SCREENS = {body};\n\n"
        "export const screen = (name) => SCREENS[name] ?? [];\n"
        "export const node = (name, id) => screen(name).find((n) => n.id === id) ?? null;\n"
        "export default SCREENS;\n"
    )
    with io.open(OUT, "w", encoding="utf-8") as f:
        f.write(js)
    total = sum(len(v) for v in screens.values())
    print(f"写入 {OUT}")
    for k, v in screens.items():
        print(f"  {k:<12} {len(v):>3}")
    print(f"合计 {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
